"""Private bounded scheduling counterexample, not GPU/emulator equivalence.

Original native enqueue, queue dispatch, DrawSync, VM/gate/integrity/acquire and
frame increment execute. Only MMIO service and IRQ entry/context are modeled.
No rendered pixels, physical timing, BIOS equivalence or whole-frame claim.
"""
from pathlib import Path
import hashlib,json,sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'tools'))
p=ROOT/'private/research/battle/trace_candidate_admission.py'
g={'__file__':str(p),'__name__':'private_cpu_definition'}
exec(compile(p.read_text().split('\nm=CPU(')[0],str(p),'exec'),g)
RAM=ROOT/'private/user_states/v004-20261027T0149/state2.ram'
B=RAM.read_bytes()
MF=json.loads((ROOT/'private/candidates/map-skip-v004/BUILD.json').read_text())['layout']
C=MF['components']; A=MF['addresses']
STOP=0x81234560; IRQSTOP=0x81234564

class Model(g['CPU']):
    def __init__(self,cost):
        code=g['words'](B[0x30000:0x157440],0x80030000)
        code.update(g['words'](B[0x200000:0x210000],0x80200000))
        super().__init__(code,0,[0]*32)
        self.memory=g['Mem'](B);self.r[28]=0x80072528
        self.mmio={0x1f801074:0x1d,0x1f8010a0:0xffffff,
                   0x1f8010a4:0,0x1f8010a8:0x401,
                   0x1f8010f0:0x3b3bbbbb,0x1f8010f4:0x940000}
        self.ticks=0;self.cost=cost;self.deadline=None;self.irq=False
        self.in_irq=False;self.events=[];self.irq_calls=0;self.waits=[]
        self.stage='init';self.current_dma=None
    def get(self,p,n=4):
        if p==0x1f801814:return 0x0c000000 # ready command/read; DMA models workload
        if 0x1f800000<=p<0x1f900000:
            if p not in self.mmio:raise ValueError(('unsupported MMIO read',hex(p),n))
            return self.mmio[p]&((1<<(8*n))-1)
        return super().get(p,n)
    def put(self,p,v,n=4):
        if 0x1f800000<=p<0x1f900000:
            self.mmio[p]=v&((1<<(8*n))-1)
            if p==0x1f8010a8 and v&0x01000000:
                if self.deadline is not None:raise AssertionError('DMA overlap')
                sync=(v>>9)&3
                if sync==1:
                    bcr=self.mmio[0x1f8010a4]
                    words=(bcr&0xffff)*(bcr>>16);kind='CLUT/block'
                elif sync==2:
                    addr=self.mmio[0x1f8010a0]&0xffffff
                    seen=set();words=0;kind='OT/linked'
                    while addr!=0xffffff:
                        if addr in seen or addr&3 or addr>=0x800000:raise AssertionError(('bad DMA link',hex(addr)))
                        seen.add(addr);tag=super().get(0x80000000|addr)
                        words+=1+(tag>>24);addr=tag&0xffffff
                else:raise AssertionError(('unsupported DMA sync',sync))
                self.current_dma={'kind':kind,'words':words,'issued_tick':self.ticks,
                                  'service_ticks':max(1,words*self.cost),'stage':self.stage}
                self.deadline=self.ticks+self.current_dma['service_ticks']
                self.events.append({'issue':dict(self.current_dma)})
            return
        super().put(p,v,n)
    def service(self):
        if self.deadline is not None and self.ticks>=self.deadline:
            self.mmio[0x1f8010a8]&=~0x01000000
            self.mmio[0x1f8010a0]=0xffffff
            self.events.append({'complete':dict(self.current_dma),'completed_tick':self.ticks})
            self.deadline=None;self.current_dma=None;self.irq=True
        # Explicit DMA2 IRQ-entry boundary, not execution of BIOS/CP0 handler.
        # Registered native callback executes, all interrupted CPU context is
        # restored. Masked sections never receive the modeled callback.
        if self.irq and not self.in_irq and self.mmio[0x1f801074]&8 and self.mmio[0x1f8010f4]&(1<<18):
            callback=super().get(0x8005b870)
            if callback:
                assert callback==0x80053fb0,hex(callback)
                context=(self.pc,self.next_pc,list(self.r),self.pending_load,self.lo,self.hi)
                self.irq=False;self.in_irq=True;self.irq_calls+=1
                try:self.invoke(callback,stop=IRQSTOP,irq=True)
                finally:
                    self.pc,self.next_pc,self.r,self.pending_load,self.lo,self.hi=context
                    self.in_irq=False
    def step(self):
        self.service()
        if self.pc==0x80053904:raise BackupReached()
        if self.pc==C['gpu_transaction']['labels']['wait']:
            self.waits.append({'tick':self.ticks,'stage':self.stage,
                'from_pc':hex(self.executed[-2]),'head':self.get(0x800613a4),
                'tail':self.get(0x800613a8),'CHCR':hex(self.get(0x1f8010a8)),
                'GPUSTAT':hex(self.get(0x1f801814))})
        if self.pc==0x8004a84c:
            # Native timeout/callback clock query only, advances from executed
            # instruction ticks. No fabricated completion or timeout return.
            assert self.r[4] in (0xffffffff,1),hex(self.r[4])
            self.r[2]=self.ticks//100000 if self.r[4]==0xffffffff else self.ticks&0xffff
            self.pc=self.r[31];self.next_pc=self.pc+4
        else:super().step()
        self.ticks+=1
    def invoke(self,entry,*,stop=STOP,end=None,args=(),irq=False,budget=5000000):
        self.pc=entry;self.next_pc=entry+4;self.r[31]=stop
        if not irq:self.r[29]=0x801ff000
        else:self.r[29]=0x807fe000
        for i,v in enumerate(args):self.r[4+i]=v
        for _ in range(budget):
            if self.pc==stop or self.pc==end:return self.r[2]
            self.step()
        raise AssertionError(('budget',hex(self.pc),self.stage))
    def row(self):
        return {'tick':self.ticks,'frame':self.get(0x800fe024),
                'controller':self.get(A['controller']),'transaction':self.get(A['transaction']),
                'gpu':self.get(A['gpu']),'queue':[self.get(0x800613a4),self.get(0x800613a8)],
                'CHCR':hex(self.get(0x1f8010a8)),'I_MASK':hex(self.get(0x1f801074)),
                'irq_callbacks':self.irq_calls}

class BackupReached(Exception):pass

def run(cost,pre_enqueue=False,frames=4,probe_after_pending=False):
    m=Model(cost);rows=[];outcome=None
    try:
        for frame in range(frames):
            m.stage='native prior-frame DrawSync(0)'
            assert m.invoke(0x80051f28,args=(0,))==0
            rows.append({'native_fence':m.row()})
            if pre_enqueue:
                # Counterfactual scheduling window only, no source patch:
                # at native31B8C/31BDC, before31E40 submits fresh GPU work.
                m.stage='owner integrity before new enqueue'
                assert m.invoke(C['presentation_master']['labels']['integrity'])==1
                m.stage='acquire at drained native fence'
                m.invoke(C['presentation_master']['labels']['acquire'])
            m.stage='original31EFC..31F64 CLUT/ClearOTag/DrawOTag'
            m.invoke(0x80031efc,end=0x80031f64)
            rows.append({'after_native_enqueues':m.row()})
            m.stage='actual VM93 gate/integrity/acquire'
            m.invoke(0x800b6e90)
            rows.append({'after_VM':m.row()})
            assert m.get(0x800fdc48)==0x80074046
            assert m.get(A['controller'])==1 and m.get(A['transaction'])==1 and m.get(A['gpu'])==0
            # Minimal suffix: real native frame increment/parity. Rendering
            # callbacks excluded, so their extra GPU work is not invented.
            m.stage='native frame increment31C18..31C40'
            m.invoke(0x80031c18,end=0x80031c40)
        m.stage='final native DrawSync(0), all submitted work serviced'
        assert m.invoke(0x80051f28,args=(0,))==0
        assert m.deadline is None and m.get(0x800613a4)==m.get(0x800613a8)
        rows.append({'final_native_drain':m.row()})
        outcome='pending repeated across bounded frames; all issued native DMA jobs eventually drained'
        if probe_after_pending:
            m.stage='owner integrity in next pre-enqueue fence window'
            assert m.invoke(C['presentation_master']['labels']['integrity'])==1
            m.stage='acquire before next native producer after pending history'
            m.invoke(C['presentation_master']['labels']['acquire'])
    except BackupReached:
        outcome='reached original StoreImage entry; stopped before backup primitive/owned VRAM transfer'
        rows.append({'backup_entry':m.row()})
    protected_unchanged=all(bytes(m.memory.b[lo:hi])==B[lo:hi] for lo,hi in
                           ((0xfdd00,0xfdda0),(0x1e6000,0x1ebb20)))
    assert protected_unchanged
    assert not m.load_hazards,m.load_hazards
    return {'service_ticks_per_DMA_word':cost,'pre_enqueue_fence_probe':pre_enqueue,
            'probe_after_pending_history':probe_after_pending,
            'outcome':outcome,'rows':rows,'DMA_events':m.events,'waits':m.waits,
            'load_hazards':m.load_hazards,'native_queue_irq_calls':m.irq_calls,
            'original_result160_and_all_unit_records_unchanged':protected_unchanged}

def main():
    report={'status':'BOUNDED_NATIVE_ENQUEUE_SCHEDULING_MODEL_NOT_RUNTIME',
      'state_RAM_SHA256':hashlib.sha256(B).hexdigest(),'resident_core_SHA256':hashlib.sha256(B[0x200000:0x210000]).hexdigest(),
      'assumptions':['One abstract tick per modeled CPU instruction, not PS1 cycles.',
        'DMA service duration is actual native BCR word count or captured OT linked-list word count multiplied by explicit scenario cost.',
        'DMA finishes only after that service budget elapses; no forced frame-boundary completion, queue head/tail edits, guard bypass or result edits.',
        'DMA2 IRQ entry/context is a host ABI boundary honoring I_MASK/DICR; registered native80053FB0 callback body executes.',
        'GPU command/read-ready bits remain set; no independent raster/FIFO/render-time model. DMA busy supplies contention.',
        'Native VSync clock query is ticks-derived; no VBlank wait/BIOS/CP0 equivalence.',
        'Uses state2 current active receipt/records. Original render callbacks and fresh packet generation are excluded; original native counter/parity suffix executes.',
        'Pre-enqueue probe calls original integrity/acquire in a hypothetical earlier scheduling window, not an implemented hook.'],
      'cases':[run(1),run(100),run(100,probe_after_pending=True)],
      'native_fence_candidates':['80031B8C: immediately after nativeDrawSync(0) at31B84 returns, beforeVSync.',
        '80031BDC: afternativeVSync pacing and before31E40 drawenv/CLUT/OT producer work; must retain verified VM/receipt/integrity ownership and fail-closed transfer contract.'],
      'limits':['Finite counterexample to unconditional progress, not proof of actual hardware starvation or whole-game success.',
        'No source/guard/media changes. Output contains hashes/counts/addresses only, no game bytes.']}
    out=ROOT/'private/research/battle/V004_NATIVE_ENQUEUE_SCHEDULING_AUDIT.json'
    out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'output':str(out),'cases':[{'cost':r['service_ticks_per_DMA_word'],'pre_enqueue':r['pre_enqueue_fence_probe'],'outcome':r['outcome'],'waits':len(r['waits']),'irq_callbacks':r['native_queue_irq_calls'],'rows':r['rows']}for r in report['cases']]},indent=2))

if __name__=='__main__':main()
