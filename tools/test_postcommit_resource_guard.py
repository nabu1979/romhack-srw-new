# SPDX-License-Identifier: MIT
"""Generated MIPS guards. Synthetic callback fixture and separately labelled
captured v005 RAM/real normal-guard case; no GPU/emulator/result commit."""
from pathlib import Path
import unittest
from native_mips import Machine,words
import postcommit_resource_guard as p
from map_display_lease import OFFSETS,STATE_BYTES as LEASE_BYTES
B=0x8020E000;S=0x80212A00;NORMAL=0x80204000;LEASE=0x80211400;ASSET=0x80211800;PACKED=0x80213000
SP=0x801FF000;STOP=0x81234560
class Memory:
    def __init__(self,b):self.b=bytearray(b)
    def __getitem__(self,p):
        if not 0x80000000<=p<0x80800000:raise KeyError(hex(p))
        return self.b[p-0x80000000]
    def __setitem__(self,p,v):
        if not 0x80000000<=p<0x80800000:raise KeyError(hex(p))
        self.b[p-0x80000000]=v
class GuardTests(unittest.TestCase):
    def fixture(self,actual=False):
        blob,a=p.generate(B,S,NORMAL,lease_state=LEASE,asset_state=ASSET,packed_ptr=PACKED)
        m=Machine(words(blob,B),B);m.memory=Memory(bytes(0x800000));self.calls=[]
        if actual:
            root=Path(__file__).resolve().parent.parent/'private/user_states/v005-lethal-20261027T0332'
            if not (root/'state1.ram').is_file():self.skipTest('private captured states unavailable')
            before=(root/'state1.ram').read_bytes();after=(root/'state2.ram').read_bytes();m.memory=Memory(before)
            # Explicit mixed-state test: current original map from before battle,
            # authenticated original saved bindings/packed bytes from same fight.
            for addr,n in((LEASE,LEASE_BYTES),(ASSET,32),(PACKED,p.PREFIX)):
                for i in range(n):m.put(addr+i,after[(addr&0x7fffff)+i],1)
            from map_normal_presentation_guard import generate
            normal,_=generate(NORMAL);self.assertLess(NORMAL+len(normal),B)
            m.code.update(words(normal,NORMAL))
        else:
            for addr,n in p.BINDINGS:
                for i in range(n):m.put(addr+i,(addr+i*7)&255,1)
            for addr,value in((0x80116328,0x80069504),(0x80100E38,0x80065504),(0x80116178,0x80065504),(0x800FEBA8,0x80061504),(0x800851B0,0x801B3000)):
                m.put(addr,value)
            for addr,n in p.BINDINGS:
                for i in range(n):m.put(LEASE+OFFSETS[addr]+i,m.get(addr+i,1),1)
            for addr,n,_ in p.SEALED:
                for i in range(n):m.put(addr+i,(addr+i*3)&255,1)
            for i in range(p.PREFIX):m.put(p.SOURCE+i,(i*11)&255,1);m.put(PACKED+i,(i*11)&255,1)
            m.put(ASSET,1)
        for i in range(p.STATE_BYTES):m.put(S+i,0,1)
        return m,a,actual
    def call(self,f,name):
        m,a,actual=f;m.pc=a.labels[name];m.next_pc=m.pc+4
        m.r=[i*0x123+7 for i in range(32)];m.r[0]=0;m.r[29]=SP;m.r[31]=STOP;before=m.r[:]
        m.writes=[];self.calls=[]
        for _ in range(800000):
            if m.pc==STOP:break
            if m.pc==NORMAL and not actual:
                self.calls.append(tuple(m.r[4:8]));expected=(0x80069504,0x80065504,0x80061504,0x801B3000)
                m.r[2]=int(tuple(m.r[4:8])==expected);m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:self.fail('instruction budget')
        self.assertFalse(m.load_hazards)
        for r in list(range(4,8))+list(range(16,24))+[28,29,30,31]:self.assertEqual(m.r[r],before[r],r)
        self.assertTrue(all(S<=addr<S+p.STATE_BYTES or SP-24<=addr<SP for addr,n,v in m.writes))
        return m.r[2]
    def test_capture_check_clear_and_publish_last(self):
        f=self.fixture();m=f[0]
        self.assertEqual(self.call(f,'capture'),1)
        writes=[x for x in m.writes if S<=x[0]<S+p.STATE_BYTES];self.assertEqual(writes[-1],(S,4,1))
        self.assertEqual(self.call(f,'check'),1);self.assertFalse(any(S<=x[0]<S+p.STATE_BYTES for x in m.writes))
        self.assertEqual(self.call(f,'clear'),1);self.assertEqual(m.get(S),0);self.assertEqual(self.call(f,'check'),0)
    def test_each_binding_drift_rejects_against_saved_not_current(self):
        for addr,n in p.BINDINGS:
            with self.subTest(address=hex(addr)):
                f=self.fixture();m=f[0];self.assertEqual(self.call(f,'capture'),1)
                m.put(addr,m.get(addr,1)^1,1);self.assertEqual(self.call(f,'check'),0)
    def test_saved_opaque_is_passed_to_normal_guard(self):
        f=self.fixture();m=f[0];m.put(LEASE+OFFSETS[0x800851AC]+4,0x801C0000)
        self.assertEqual(self.call(f,'capture'),0);self.assertEqual(self.calls[0][3],0x801C0000);self.assertEqual(m.get(S),0)
    def test_arena_descriptor_and_source_drift(self):
        for addr in(0x801160F0,0x801160F4,0x80101C98,0x80101C98+119,p.SOURCE,p.SOURCE+p.PREFIX-1,PACKED+41):
            with self.subTest(address=hex(addr)):
                f=self.fixture();m=f[0];self.assertEqual(self.call(f,'capture'),1)
                m.put(addr,m.get(addr,1)^1,1);self.assertEqual(self.call(f,'check'),0)
    def test_preflight_busy_and_active_lease_reject(self):
        for addr,val in((ASSET,0),(ASSET+4,1),(LEASE,1),(LEASE+4,7)):
            f=self.fixture();m=f[0];m.put(addr,val);self.assertEqual(self.call(f,'capture'),0);self.assertEqual(m.get(S),0)
    def test_actual_prebattle_async_read_state_rejects_without_normalizing(self):
        f=self.fixture(actual=True);m=f[0]
        # Captured before-Square point is still prompt setup with callback15
        # async reader. Do not erase it to manufacture real-profile success.
        self.assertEqual(m.get(0x80115EAC+15*4),0x80033144)
        self.assertEqual(self.call(f,'capture'),0);self.assertEqual(m.get(S),0)
        self.assertEqual(m.get(0x80115EAC+15*4),0x80033144)
        self.assertEqual(self.call(f,'check'),0)
    def test_mutable_actor_palette_and_queue_not_sealed(self):
        f=self.fixture();m=f[0];self.assertEqual(self.call(f,'capture'),1)
        for addr in(0x801E6000,0x80100E3C,0x80065504,0x8015BA9C):m.put(addr,m.get(addr)^1)
        self.assertEqual(self.call(f,'check'),1)

    def test_layout_rejects_actual_alias_and_unknown_profile(self):
        kw=dict(lease_state=LEASE,asset_state=ASSET,packed_ptr=PACKED)
        for extra in({'state':LEASE},{'packed_ptr':S},{'normal_admit_entry':B},{'source':p.SOURCE+4},{'prefix':p.PREFIX-1},{'old_pool':0x80180000},{'base':S-4}):
            args=dict(base=B,state=S,normal_admit_entry=NORMAL,**kw);args.update(extra)
            with self.subTest(extra=extra),self.assertRaises(ValueError):p.generate(**args)
if __name__=='__main__':unittest.main()
