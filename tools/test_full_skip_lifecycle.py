# SPDX-License-Identifier: MIT
"""Source-only linked lifecycle, native CPU paths and explicit DMA/CLUT models.
Not real GPU, GTE renderer, CD I/O, input acceptance or playable-ROM validation.
"""
import unittest,collections,hashlib
from native_mips import words,signed
from test_map_display_scripts import ArithmeticMachine
from test_map_vram_transaction import HardwareModel
from test_map_display_components import BOOT,MAP,load_code
from test_combat_commit_native import run_commit,UNITS as BASELINE_UNITS,ROLE_IDS as BASELINE_IDS
from test_map_normal_presentation_guard import fixture as normal_fixture
from private_test_inputs import read_original_asset
import skip_component_layout as layout
import skip_full_resident as resident
import skip_single_press_v2 as receipt
import skip_presentation_controller as ctl
from skip_core import IP,OPCODE,DEPTH,STACK,OVERLAY,CONDITION
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ
from map_asset_preflight import SOURCE,PREFIX
from map_vram_transaction import GUARDS
from map_display_lease import FIELDS
STOP=0x81234560;SP=0x801FF000;UNIT=0x801E6000;MAPUNIT=0x80100E3C
FRAME=0x800B6E90;DISPATCH=0x800B6E98;RECORD=0x800FDD00
REPORT=[]
class Trace:
    def __init__(self):self.counts=collections.Counter();self.total=0
    def append(self,p):self.total+=1;self.counts[p]+=1
    def count(self,p):return self.counts[p]
class LifecycleMachine(HardwareModel,ArithmeticMachine):pass

class Lifecycle:
    def __init__(self,records,counter=False,prompt_active=False):
        self.counter=counter;self.caller_ip=0x80116F9A if counter else 0x80117341
        raw,self.manifest=resident.generate();self.addr=self.manifest['addresses'];self.components=self.manifest['components']
        code=load_code();code.update(words(raw,layout.CODE))
        self.m=m=LifecycleMachine(code,FRAME,[0]*32)
        # Explicit synthetic initialized RAM, not captured runtime state.
        m.memory={p:0 for p in range(0x80030000,layout.END)}
        for base,data in ((0x80030000,BOOT.read_bytes()[2048:]),(0x80116370,MAP.read_bytes()),(layout.CODE,raw),(SOURCE,read_original_asset('MAP/ANIME.DAT')[:PREFIX])):
            m.memory.update({base+i:v for i,v in enumerate(data)})
        profile=normal_fixture();m.memory.update(profile.memory)
        self.prompt_active=prompt_active;self.prompt_frames=[]
        if prompt_active:
            # Source-backed final player text record profile, not captured GPU.
            for p,v in ((0x80115EC0,0x800DAB20),(0x800F83E4,0x008B0005),
                        (0x800F83E8,0x79C0008F),(0x800F83EC,0x0000010B)):
                m.put(p,v)
            m.put(0x800F95C0,16,2);m.put(0x800F95C2,16,2)
            m.put(0x800612A4,1024,2);m.put(0x800612A6,512,2)
        # profile's private code at805B0000 is outside resident ownership and unused.
        for p in range(0x80061504,0x80069504):m.put(p,(p*7)&255,1)
        for p in(0x800FDF7C,0x800FE004,0x800FE008):m.put(p,0)
        for p,v in GUARDS.items():m.put(p,v)
        m.put(0x800612A2,0,1);m.put(0x800613A4,0);m.put(0x800613A8,0);m.put(0x1F801074,0x145,2)
        for p,v,n in ((0x800FDCFC,0,4),(0x801028B4,UNIT,4),(0x801028B0,1,1),
             (0x800F76D5,0,1),(0x80122AC4,0x801F0000,4),(0x801F0000,3,1)):
            m.put(p,v,n)
        for role,(idx,hp) in enumerate(((1,1000),(2,1200))):
            for p in range(UNIT+idx*324,UNIT+(idx+1)*324):m.put(p,0,1)
            m.put(UNIT+idx*324,0x80000003|(hp<<13));m.put(UNIT+idx*324+4,1500)
            m.put(UNIT+idx*324+9,80,1);m.put(UNIT+idx*324+0x28+role*16,12,1)
            m.put(0x80116188+role,idx,1);m.put(0x80100E30+role,role,1)
            for p in range(MAPUNIT+idx*32,MAPUNIT+(idx+1)*32):m.put(p,0,1)
            m.put(MAPUNIT+idx*32,9,1);m.put(MAPUNIT+idx*32+1,7,1)
        for p in range(RECORD,RECORD+160):m.put(p,0,1)
        for i,(flag,damage) in enumerate(records):
            m.put(RECORD+40*i,flag);m.put(RECORD+40*i+8,damage)
            m.put(RECORD+40*i+0x22,7,1);m.put(RECORD+40*i+0x23,1,1)
        # Native visible unit/shadow prerequisites (synthetic type/category
        # tables, not a captured frame or game assets). Pointers/strides audited
        # from 27644/27B70; visibility bit16 exercises actual packet bodies.
        for idx in(1,2):m.put(MAPUNIT+idx*32+8,0x10000)
        for p,v in((0x80123580,0x801F1000),(0x80123584,0x801F1100),(0x801576E8,0x80161A68)):m.put(p,v)
        for p,n in((0x801F1000,80),(0x801F1100,160),(0x80161A68,2)):
            for i in range(n):m.put(p+i,0,1)
        m.put(0x801F0000,0,1)
        assert m.code[0x80031A98]==0x3C1C8007 and m.code[0x80031A9C]==0x279C2528
        m.r[28]=0x80072528 # actual BOOT initialization, not arbitrary GP
        # Actual resident cold initializer, including embedded script copy.
        m.r[29]=SP;m.r[31]=STOP;m.pc=self.manifest['init_entry'];m.next_pc=m.pc+4
        initial_saved=m.r[16:32]
        for self.init_steps in range(300000):
            if m.pc==STOP:break
            m.step()
        else:raise AssertionError('native cold init budget')
        assert m.r[2]==1 and m.r[16:32]==initial_saved
        assert m.get(self.manifest['ready_address'])==0
        script_size=next(row['end']-row['start']for row in self.manifest['spans']if row['name']=='data:scripts')
        assert hashlib.sha256(bytes(m.get(self.addr['scripts']+i,1)for i in range(script_size))).hexdigest()==self.manifest['script_sha256']
        # Sealed93 fixture. Real player/counter input adapters tested separately.
        m.put(IP,0x80074046);m.put(OPCODE,0x93);m.put(DEPTH,2 if counter else 3);m.put(CONDITION,0xA5A5A5A1);m.put(OVERLAY,1)
        for i in range(16):m.put(STACK+4*i,0x80116000+4*i)
        m.put(STACK+4,0x80116F99 if counter else 0x801165B3);m.put(STACK+8,0x80117340)
        # Source-audited player165B3 ordinary/no-audio-child continuation.
        # Synthetic native UI/audio context, not completion event injection.
        m.put(0x80116190,1,2);m.put(0x801571B4,2,2);m.put(0x80156D70,0,1)
        m.put(0x801598C8,0x801B0000)
        for p in range(0x801B0000,0x801B1000):m.put(p,255,1)
        m.put(0x8007808C,1);m.put(0x800FED56,0,1);m.put(0x800814E2+28,0xFF00,2)
        m.put(0x800FED61,m.get(0x800FED61,1)&~2,1)
        for off,v in ((receipt.GEN,7),(receipt.REQUEST_GEN,7),(receipt.VALID,1),(receipt.STAGE,3),(receipt.CAP_DEPTH,1 if counter else 2),(receipt.ANCHOR_DEPTH,2 if counter else 3),(receipt.KIND,receipt.COUNTER if counter else receipt.PLAYER),(BRIDGE_REQUEST_SEQ,1)):
            m.put(receipt.STATE+off,v)
        for i in range(2 if counter else 3):m.put(receipt.STATE+receipt.PREFIX+4*i,m.get(STACK+4*i))
        m.put(self.manifest['ready_address'],1)
        # Declared completed MAP postdecode boundary, alongside READY. Native
        # epoch production/ABI is verified separately, not fabricated here as I/O.
        m.put(self.manifest['map_epoch_address'],1)
        gate=self.components['display_gate']['base'];m.code[0x800C9FD0]=(2<<26)|((gate>>2)&0x3ffffff);m.code[0x800C9FD4]=0
        # Actual newly linked dispatch/root/restore wrappers; no direct token mint.
        for name in ('dispatch','root','restore'):
            address,preimage=receipt.HOOKS[name]
            assert (m.code[address],m.code[address+4])==preimage
            target=self.components['postcommit_dispatch']['labels'][name]
            m.code[address]=(2<<26)|((target>>2)&0x3ffffff);m.code[address+4]=0
        # Publish the exact graphics20 table hook as the loader contract does.
        import voltes_scene2_cut as voltes
        assert m.get(voltes.HOOK)==voltes.ORIGINAL
        m.put(voltes.HOOK,self.components['voltes_scene2_cut']['labels']['entry'])
        m.r[29]=SP;m.r[31]=STOP;m.executed=Trace();m.writes=[]
        self.pending=None;self.primitive_return=None;self.events=[];self.task_kinds=[]
        self.vram=bytes((i*17+3)&255 for i in range(28800));self.original_vram=self.vram
        self.clut=bytes(m.get(0x80061504+i,1)for i in range(0x4000))
        self.original_units=self.capture(UNIT+324,648);self.original_results=self.capture(RECORD,160)
        self.original_pool=self.capture(0x80069504,24576)
        self.original_fields={p:self.capture(p,n)for p,n,_ in FIELDS}
        self.original_palette=self.capture(0x80065504,0x4000)
        self.execute(0x80124A84);self.execute(0x800EAB14)
        self.expected_clut=self.capture(0x80061504,0x4000)
    def capture(self,p,n):return bytes(self.m.get(p+i,1)for i in range(n))
    def execute(self,entry,stop=STOP,budget=7000000):
        m=self.m;m.pc=entry;m.next_pc=entry+4;m.r[31]=STOP
        for _ in range(budget):
            if m.pc==stop:return
            if m.pc==DISPATCH and m.get(IP)==self.caller_ip:return
            if m.pc==self.components['task_driver']['labels']['start']:
                self.task_kinds.append(m.r[5])
                if self.prompt_active and not self.counter:
                    import skip_presentation_master as master
                    assert m.get(0x800F83E4)==0x008B0004
                    assert m.get(0x800FE024)>m.get(self.addr['master']+master.PROMPT_FRAME)
                    self.prompt_frames.append(m.get(0x800FE024))
            if m.pc in(0x80053904,0x800536B0):
                assert m.get(0x1F801074,2)==0
                assert tuple(m.get(m.r[4]+2*i,2)for i in range(4))==(322,8,60,240)
                m.primitive='backup' if m.pc==0x80053904 else ('upload' if m.r[5]==self.manifest['decoded_groups'][0] else 'restore')
                self.primitive_return=m.r[31];self.events.append(m.primitive)
            if self.primitive_return==m.pc:
                assert m.r[2]==0,('native primitive failed',hex(m.r[2]))
                self.pending=m.primitive;m.primitive=None;self.primitive_return=None
            if m.pc==0x8004A84C:
                assert m.r[4]==0xffffffff;m.r[2]=100;self.ret()
            elif m.pc==0xA0:
                if m.r[9]==0x1B:
                    n=0
                    while m.get(m.r[4]+n,1):n+=1
                    m.r[2]=n
                elif m.r[9]==0x2B:
                    for i in range(m.r[6]):m.put(m.r[4]+i,m.r[5]&255,1)
                    m.r[2]=m.r[4]
                else:raise AssertionError(('unsupported BIOS',hex(m.r[9])))
                self.ret()
            else:m.step()
        raise AssertionError(('instruction budget',hex(m.pc),m.get(self.addr['controller']),m.get(self.addr['transaction'])))
    def ret(self):self.m.pc=self.m.r[31];self.m.next_pc=self.m.pc+4
    def complete_dma(self):
        m=self.m
        if self.pending=='backup':
            m.memory.update({self.addr['backup']+i:v for i,v in enumerate(self.vram)})
        elif self.pending in('upload','restore'):
            p=self.manifest['decoded_groups'][0] if self.pending=='upload' else self.addr['backup']
            self.vram=self.capture(p,28800)
        self.pending=None;m.dma_active=False
    def callback_counts(self):
        m=self.m
        counts={hex(p):m.executed.count(p)for p in(0x80124A84,0x800EAB14,0x80124F64,0x80127644,0x801277C0,0x80127B70,0x80127CE0,0x80127904,0x80127AC4,0x80127E50,0x80127F18,0x801259A4,0x80125CD4,0x80050E00,0x80037F84)}
        counts['executed_COP2_instructions']=sum(n for p,n in m.executed.counts.items()if m.code.get(p,0)>>26==0x12)
        return counts
    def prepare_next_miss(self):
        m=self.m
        # Runtime states are deliberately NOT reset. Only the next battle's
        # legitimate resolved record/context/receipt are synthetic fixture input.
        phases=[m.get(self.addr[k])for k in('controller','transaction','gpu','lease','task','sequence')]
        assert phases==[ctl.CONSUMED,10,4,0,0,2],phases
        assert self.pending is None and not m.dma_active
        for p in range(RECORD,RECORD+160):m.put(p,0,1)
        m.put(RECORD,0x40070);m.put(RECORD+0x22,7,1);m.put(RECORD+0x23,1,1)
        m.put(IP,0x80074046);m.put(OPCODE,0x93);m.put(DEPTH,3);m.put(CONDITION,0xA5A5A5A1);m.put(0x800FDCFC,0)
        m.put(STACK,0x80116000);m.put(STACK+4,0x801165B3);m.put(STACK+8,0x80117340)
        for off,v in((receipt.GEN,8),(receipt.REQUEST_GEN,8),(receipt.VALID,1),(receipt.STAGE,3),(receipt.CAP_DEPTH,2),(receipt.ANCHOR_DEPTH,3),(receipt.KIND,receipt.PLAYER),(BRIDGE_REQUEST_SEQ,2)):
            m.put(receipt.STATE+off,v)
        for i in range(3):m.put(receipt.STATE+receipt.PREFIX+4*i,m.get(STACK+4*i))
        m.r[29]=SP;m.r[31]=STOP
        self.original_units=self.capture(UNIT+324,648);self.original_results=self.capture(RECORD,160)
        self.original_fields={p:self.capture(p,n)for p,n,_ in FIELDS}
        self.events=[];self.task_kinds=[];m.executed=Trace();m.writes=[]
        return phases
    def continue_to_commit(self):
        # Resume the exact suspended native VM context. No entry jump, VM IP,
        # stack, receipt, unit or result changes are made here.
        m=self.m;assert m.pc==DISPATCH and m.get(IP)==self.caller_ip
        boundaries=[];commit_return=None;reached=False
        for instructions in range(20000):
            if commit_return==m.pc:
                assert m.r[2]==0x6001
                return dict(boundaries=boundaries,instructions=instructions,return_pc=hex(commit_return))
            if m.pc==DISPATCH:boundaries.append([hex(m.get(OPCODE)),hex(m.get(IP))])
            if m.pc==0x80141FB4:
                assert not reached,'duplicate commit entry'
                assert self.capture(UNIT+324,648)==self.original_units
                assert self.capture(RECORD,160)==self.original_results
                reached=True;commit_return=m.r[31]
            if m.pc in(STOP,0xA0):raise AssertionError(('unclosed native caller frontier',hex(m.pc),boundaries))
            m.step()
        raise AssertionError(('native caller/commit instruction budget',hex(m.pc)))
    def assert_no_gameplay_writes(self):
        protected=((UNIT+324,UNIT+972),(RECORD,RECORD+160),(0x80069504,0x8006F504))
        for p,n,v in self.m.writes:
            assert not any(p<hi and p+n>lo for lo,hi in protected),('presentation wrote protected bytes',hex(p),n)
    def run(self):
        m=self.m;start_frame=getattr(self,'next_frame',0)
        for offset in range(350):
            frame=start_frame+offset
            self.complete_dma()
            # Explicit GPU CLUT upload model at original main-loop ordering,
            # before VM93. Native palette callbacks execute after VM93 below.
            m.put(0x800FE024,frame)
            # Explicit model has completed prior DMA above. Execute real linked
            # service BEFORE next CLUT/OT window; wrapper/native enqueue timing
            # is covered by separate native scheduling tests, not this fixture.
            self.execute(self.components['frame_service']['labels']['service'])
            self.clut=self.capture(0x80061504,0x4000)
            self.execute(FRAME)
            phase=m.get(self.addr['controller']);self.assert_no_gameplay_writes()
            if phase==ctl.FAULT:raise AssertionError(('controller fault',frame,m.get(self.addr['transaction']),hex(m.get(IP))))
            assert self.capture(UNIT+324,648)==self.original_units
            assert self.capture(RECORD,160)==self.original_results
            if phase==ctl.CONSUMED:
                assert m.pc==DISPATCH and m.get(IP)==self.caller_ip
                self.next_frame=frame+1;return offset+1
            assert m.get(IP)==0x80074046,('native fallback',frame,hex(m.get(IP)))
            self.execute(0x80124A84);self.execute(0x800EAB14)
            self.execute(0x800E8E18,0x800E9150)
            self.assert_no_gameplay_writes();m.writes.clear()
        raise AssertionError('lifecycle never completed')

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class FullLifecycleTests(unittest.TestCase):
    def test_hit_miss_zero_and_two_records(self):
        for name,records,kinds in [('hit',[(0x40870,250)],[0,1]),('miss',[(0x40070,0)],[3,2]),('zero',[(0x40870,0)],[0,2]),('two',[(0x870,100),(0x40870,70)],[0,1,0,1]),('weapon_selector1',[(0x41870,250)],[0,1]),('player_prompt_retire',[(0x40870,250)],[0,1])]:
            with self.subTest(case=name):
                f=Lifecycle(records,prompt_active=name=='player_prompt_retire');frames=f.run();m=f.m
                print('lifecycle',name,frames,'frames',m.executed.total,'instructions',flush=True)
                self.assertEqual(f.task_kinds,kinds);self.assertEqual(f.events,['backup','upload','restore'])
                self.assertEqual(f.vram,f.original_vram);self.assertEqual(f.capture(0x80069504,24576),f.original_pool)
                self.assertEqual(f.capture(0x80065504,0x4000),f.original_palette)
                self.assertEqual(f.clut,f.expected_clut)
                for p,n,_ in FIELDS:self.assertEqual(f.capture(p,n),f.original_fields[p],hex(p))
                self.assertEqual(m.executed.count(0x800B72CC),1)
                self.assertEqual(m.executed.count(0x80140374),0);self.assertEqual(m.executed.count(0x80141FB4),0)
                self.assertFalse(m.load_hazards)
                # Same-record original baseline followed by continuous native
                # caller->3D04->3D00 on the actual restored lifecycle context.
                bm,_=run_commit(BOOT.read_bytes(),MAP.read_bytes(),[(flag,damage,0,7,1)for flag,damage in records],initialize_only=True)
                for _ in range(10000):
                    if bm.pc==STOP:break
                    bm.step()
                else:self.fail('native baseline commit budget')
                self.assertEqual(bm.r[2],0x6001)
                baseline={'hp':[(bm.get(BASELINE_UNITS+i*324)>>13)&0x1ffff for i in BASELINE_IDS],
                          'en':[bm.get(BASELINE_UNITS+i*324+9,1)for i in BASELINE_IDS],
                          'ammo':[bm.get(BASELINE_UNITS+i*324+0x28+r*16,1)for r,i in enumerate(BASELINE_IDS)]}
                route=f.continue_to_commit()
                actual={'hp':[(m.get(UNIT+i*324)>>13)&0x1ffff for i in(1,2)],
                        'en':[m.get(UNIT+i*324+9,1)for i in(1,2)],
                        'ammo':[m.get(UNIT+i*324+0x28+r*16,1)for r,i in enumerate((1,2))]}
                self.assertEqual(actual,baseline)
                self.assertEqual(m.r[2],0x6001)
                self.assertEqual(m.executed.count(0x80141FB4),1)
                self.assertEqual(m.executed.count(0x80140374),0)
                REPORT.append(dict(case=name,frames=frames,task_kinds=f.task_kinds,transfers=f.events,
                    lifecycle_stop='original3D00 returned to original3D dispatcher80141FA4 after continuous player caller path',
                    cold_init_instructions=f.init_steps,resident_code_sha256=f.manifest['code_sha256'],
                    original_3D00=actual,original_3D00_calls=1,calculation_calls=0,native_caller_route=route,
                    prompt_active_fixture=f.prompt_active,prompt_task_frames=f.prompt_frames,
                    native_callback_counts=f.callback_counts(),caller_to_commit_VM_path_executed=True,GPU='explicit DMA/CLUT model, no hardware'))
                self.assertFalse(m.load_hazards)
                for pc in (0x80127904,0x80127AC4,0x80127E50,0x80127F18):self.assertGreater(m.executed.count(pc),0,hex(pc))
                self.assertEqual(f.callback_counts()['executed_COP2_instructions'],0)
                if name=='hit':
                    old_frame=f.next_frame;phases=f.prepare_next_miss();second_frames=f.run()
                    self.assertGreater(f.next_frame,old_frame)
                    self.assertEqual(f.task_kinds,[3,2]);self.assertEqual(f.events,['backup','upload','restore'])
                    self.assertEqual(f.vram,f.original_vram);self.assertEqual(f.clut,f.expected_clut)
                    self.assertEqual(f.capture(0x80069504,24576),f.original_pool)
                    self.assertEqual(f.capture(0x80065504,0x4000),f.original_palette)
                    for p,n,_ in FIELDS:self.assertEqual(f.capture(p,n),f.original_fields[p],hex(p))
                    second_route=f.continue_to_commit()
                    self.assertEqual([(m.get(UNIT+i*324)>>13)&0x1ffff for i in(1,2)],[1000,950])
                    self.assertEqual([m.get(UNIT+i*324+9,1)for i in(1,2)],[66,80])
                    self.assertEqual(m.executed.count(0x80141FB4),1);self.assertEqual(m.executed.count(0x80140374),0)
                    self.assertFalse(m.load_hazards)
                    print('same-machine second MISS',second_frames,'frames',flush=True)
                    REPORT.append(dict(case='same_machine_hit_then_miss',frames=second_frames,
                        initial_runtime_phases=phases,no_runtime_reset=True,GEN=8,SEQ=2,
                        first_next_epoch=old_frame,second_next_epoch=f.next_frame,native_caller_route=second_route,
                        native_callback_counts=f.callback_counts(),original_3D00_calls=1,calculation_calls=0))
    def test_counter_no_audio_child_continuous_lifecycle(self):
        f=Lifecycle([(0x40870,250)],counter=True);m=f.m;frames=f.run()
        self.assertEqual(m.get(IP),0x80116F9A);self.assertEqual(m.get(DEPTH),1)
        self.assertEqual(m.executed.count(0x800B72CC),1)
        self.assertEqual(f.task_kinds,[0,1]);self.assertEqual(f.events,['backup','upload','restore'])
        self.assertEqual(f.capture(0x80069504,24576),f.original_pool)
        self.assertEqual(f.capture(0x80065504,0x4000),f.original_palette)
        self.assertEqual(f.vram,f.original_vram);self.assertEqual(f.clut,f.expected_clut)
        for p,n,_ in FIELDS:self.assertEqual(f.capture(p,n),f.original_fields[p],hex(p))
        route=f.continue_to_commit()
        self.assertEqual([(m.get(UNIT+i*324)>>13)&0x1ffff for i in(1,2)],[1000,950])
        self.assertEqual([m.get(UNIT+i*324+9,1)for i in(1,2)],[73,80])
        self.assertEqual([m.get(UNIT+i*324+0x28+r*16,1)for r,i in enumerate((1,2))],[11,12])
        self.assertEqual(m.executed.count(0x80141FB4),1);self.assertEqual(m.executed.count(0x80140374),0)
        self.assertFalse(m.load_hazards)
        REPORT.append(dict(case='counter_no_audio_child',frames=frames,task_kinds=f.task_kinds,
            transfers=f.events,cold_init_instructions=f.init_steps,resident_code_sha256=f.manifest['code_sha256'],
            native_caller_route=route,native_callback_counts=f.callback_counts(),
            original_3D00_calls=1,calculation_calls=0,caller_to_commit_VM_path_executed=True,
            receipt='counter KIND,depth2/CAP1/anchor16F99; sealed fixture, not input adapter',
            audio='native0F no-child branch under explicit audited synthetic context; no I/O completion injection'))
        print('counter no audio child',frames,'frames',route,flush=True)
if __name__=='__main__':unittest.main()
