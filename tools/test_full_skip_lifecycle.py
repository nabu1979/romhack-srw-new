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
    def __init__(self,records):
        raw,self.manifest=resident.generate();self.addr=self.manifest['addresses'];self.components=self.manifest['components']
        code=load_code();code.update(words(raw,layout.CODE))
        self.m=m=LifecycleMachine(code,FRAME,[0]*32)
        # Explicit synthetic initialized RAM, not captured runtime state.
        m.memory={p:0 for p in range(0x80030000,layout.END)}
        for base,data in ((0x80030000,BOOT.read_bytes()[2048:]),(0x80116370,MAP.read_bytes()),(layout.CODE,raw),(SOURCE,read_original_asset('MAP/ANIME.DAT')[:PREFIX])):
            m.memory.update({base+i:v for i,v in enumerate(data)})
        profile=normal_fixture();m.memory.update(profile.memory)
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
        m.put(IP,0x80074046);m.put(OPCODE,0x93);m.put(DEPTH,3);m.put(CONDITION,0xA5A5A5A1);m.put(OVERLAY,1)
        for i in range(16):m.put(STACK+4*i,0x80116000+4*i)
        m.put(STACK+8,0x80117340)
        for off,v in ((receipt.GEN,7),(receipt.REQUEST_GEN,7),(receipt.VALID,1),(receipt.STAGE,3),(receipt.CAP_DEPTH,2),(receipt.ANCHOR_DEPTH,3),(receipt.KIND,receipt.PLAYER),(BRIDGE_REQUEST_SEQ,1)):
            m.put(receipt.STATE+off,v)
        for i in range(3):m.put(receipt.STATE+receipt.PREFIX+4*i,m.get(STACK+4*i))
        m.put(self.manifest['ready_address'],1)
        gate=self.components['display_gate']['base'];m.code[0x800C9FD0]=(2<<26)|((gate>>2)&0x3ffffff);m.code[0x800C9FD4]=0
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
            if m.pc==DISPATCH and m.get(IP)==0x80117341:return
            if m.pc==self.components['task_driver']['labels']['start']:self.task_kinds.append(m.r[5])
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
    def assert_no_gameplay_writes(self):
        protected=((UNIT+324,UNIT+972),(RECORD,RECORD+160),(0x80069504,0x8006F504))
        for p,n,v in self.m.writes:
            assert not any(p<hi and p+n>lo for lo,hi in protected),('presentation wrote protected bytes',hex(p),n)
    def run(self):
        m=self.m
        for frame in range(350):
            self.complete_dma()
            # Explicit GPU CLUT upload model at original main-loop ordering,
            # before VM93. Native palette callbacks execute after VM93 below.
            self.clut=self.capture(0x80061504,0x4000)
            m.put(0x800FE024,frame)
            self.execute(FRAME)
            phase=m.get(self.addr['controller']);self.assert_no_gameplay_writes()
            if phase==ctl.FAULT:raise AssertionError(('controller fault',frame,m.get(self.addr['transaction']),hex(m.get(IP))))
            assert self.capture(UNIT+324,648)==self.original_units
            assert self.capture(RECORD,160)==self.original_results
            if phase==ctl.CONSUMED:
                assert m.pc==DISPATCH and m.get(IP)==0x80117341
                return frame+1
            assert m.get(IP)==0x80074046,('native fallback',frame,hex(m.get(IP)))
            self.execute(0x80124A84);self.execute(0x800EAB14)
            self.execute(0x800E8E18,0x800E9150)
            self.assert_no_gameplay_writes();m.writes.clear()
        raise AssertionError('lifecycle never completed')

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class FullLifecycleTests(unittest.TestCase):
    def test_hit_miss_zero_and_two_records(self):
        for name,records,kinds in [('hit',[(0x40800,250)],[0,1]),('miss',[(0x40000,0)],[3,2]),('zero',[(0x40800,0)],[0,2]),('two',[(0x800,100),(0x40800,70)],[0,1,0,1])]:
            with self.subTest(case=name):
                f=Lifecycle(records);frames=f.run();m=f.m
                print('lifecycle',name,frames,'frames',m.executed.total,'instructions',flush=True)
                self.assertEqual(f.task_kinds,kinds);self.assertEqual(f.events,['backup','upload','restore'])
                self.assertEqual(f.vram,f.original_vram);self.assertEqual(f.capture(0x80069504,24576),f.original_pool)
                self.assertEqual(f.capture(0x80065504,0x4000),f.original_palette)
                self.assertEqual(f.clut,f.expected_clut)
                for p,n,_ in FIELDS:self.assertEqual(f.capture(p,n),f.original_fields[p],hex(p))
                self.assertEqual(m.executed.count(0x800B72CC),1)
                self.assertEqual(m.executed.count(0x80140374),0);self.assertEqual(m.executed.count(0x80141FB4),0)
                self.assertFalse(m.load_hazards)
                # Separate differential component check: explicitly call original
                # 3D00 on the preserved records after native08. This does NOT
                # claim the intervening caller80117341->3D00 VM path was run.
                bm,_=run_commit(BOOT.read_bytes(),MAP.read_bytes(),[(flag,damage,0,7,1)for flag,damage in records],initialize_only=True)
                for _ in range(10000):
                    if bm.pc==STOP:break
                    bm.step()
                else:self.fail('native baseline commit budget')
                self.assertEqual(bm.r[2],0x6001)
                baseline={'hp':[(bm.get(BASELINE_UNITS+i*324)>>13)&0x1ffff for i in BASELINE_IDS],
                          'en':[bm.get(BASELINE_UNITS+i*324+9,1)for i in BASELINE_IDS],
                          'ammo':[bm.get(BASELINE_UNITS+i*324+0x28+r*16,1)for r,i in enumerate(BASELINE_IDS)]}
                f.execute(0x80141FB4)
                actual={'hp':[(m.get(UNIT+i*324)>>13)&0x1ffff for i in(1,2)],
                        'en':[m.get(UNIT+i*324+9,1)for i in(1,2)],
                        'ammo':[m.get(UNIT+i*324+0x28+r*16,1)for r,i in enumerate((1,2))]}
                self.assertEqual(actual,baseline)
                self.assertEqual(m.r[2],0x6001)
                self.assertEqual(m.executed.count(0x80141FB4),1)
                self.assertEqual(m.executed.count(0x80140374),0)
                REPORT.append(dict(case=name,frames=frames,task_kinds=f.task_kinds,transfers=f.events,
                    lifecycle_stop='native08 returned to player caller80117341 before commit',
                    cold_init_instructions=f.init_steps,resident_code_sha256=f.manifest['code_sha256'],
                    separate_original_3D00=actual,original_3D00_calls=1,calculation_calls=0,
                    caller_to_commit_VM_path_executed=False,GPU='explicit DMA/CLUT model, no hardware'))
if __name__=='__main__':unittest.main()
