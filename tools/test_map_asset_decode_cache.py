# SPDX-License-Identifier: MIT
"""Standalone generated MIPS + actual original decoder; no game/GPU/CD run."""
import unittest
from native_mips import Machine,words
from verify_lzb_native import Trace
import test_map_asset_preflight as original_tests
STOP=original_tests.STOP
import map_asset_preflight as p
import map_asset_decode_cache as c
import map_miss_asset as miss
BASE,CS,CD=0x80400000,0x80410000,0x80411000
ROOT,GEN,EPOCH=0x8007253c,0x8021000c,0x80210f00
class CacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):original_tests.AssetTests.setUpClass()
    def fixture(self):
        pb,pa=p.generate();kw=dict(state=p.STATE,packed=p.PACKED,decoded=p.DECODED,cache_state=CS,cache_data=CD,root_field=ROOT,gen_field=GEN,map_epoch_field=EPOCH)
        cb,ca=c.generate(BASE,p.ENTRY,pa.labels['crc'],**kw)
        code=words(pb,p.ENTRY);code.update(words(cb,BASE));code.update(words(original_tests.AssetTests.decoder,p.NATIVE))
        m=Machine(code,BASE,[0]*32)
        for start,raw in ((p.ENTRY,pb),(BASE,cb),(p.SOURCE,original_tests.AssetTests.source)):
            m.memory.update({start+i:b for i,b in enumerate(raw)})
        for start,n in ((p.STATE,32),(CS,c.CACHE_SIZE)):
            for off in range(0,n,4):m.put(start+off,0)
        for adr,v in ((ROOT,0x80072540),(GEN,7),(EPOCH,1)):m.put(adr,v)
        for i in range(5):m.put(p.GLOBALS+i*4,0xdead1000+i)
        self.entry=ca.labels['entry'];return m,ca,kw
    def run_call(self,m,entry=None,source=p.SOURCE,n=p.PREFIX,inject=None):
        r=[0x12340000+i for i in range(32)];r[0]=0;r[4]=source;r[5]=n;r[29]=0x801ff000;r[31]=STOP
        entry=self.entry if entry is None else entry
        m.r=r.copy();m.pc=entry;m.next_pc=entry+4;m.pending_load=None
        m.executed=Trace();m.writes=[];m.load_hazards=[];m.hi=0xabc;m.lo=0xdef
        prior=[m.get(p.GLOBALS+i*4)for i in range(5)];calls=0
        while m.pc!=STOP:
            if m.executed.count>3000000:raise AssertionError('budget')
            if m.pc==p.NATIVE:calls+=1
            if inject:inject(m)
            m.step()
        self.assertFalse(m.load_hazards);self.assertEqual(m.r[16:32],r[16:32]);self.assertEqual((m.hi,m.lo),(0xabc,0xdef))
        for i in range(1,32):
            if i!=2:self.assertEqual(m.r[i],r[i],f'register{i}')
        self.assertEqual([m.get(p.GLOBALS+i*4)for i in range(5)],prior)
        spans=((p.STATE,p.STATE+32),(CS,CS+c.CACHE_SIZE),(CD,CD+p.DECODED_BYTES),(p.PACKED,p.PACKED+p.PREFIX),(p.DECODED,p.DECODED+p.DECODED_BYTES),(p.GLOBALS,p.GLOBALS+20),(r[29]-c.FRAME-8,r[29]))
        for addr,size,_ in m.writes:self.assertTrue(any(lo<=addr<addr+size<=hi for lo,hi in spans),hex(addr))
        return calls,m.executed.count
    def raw(self,m,adr,n):return bytes(m.get(adr+i,1)for i in range(n))
    def test_cold_warm_and_miss_addon(self):
        m,a,_=self.fixture();cold=self.run_call(m);self.assertEqual(cold[0],5);self.assertEqual(m.r[2],1)
        expected=self.raw(m,p.DECODED,p.DECODED_BYTES);self.assertEqual(self.raw(m,CD,p.DECODED_BYTES),expected)
        original,_=original_tests.AssetTests().run_case()
        self.assertEqual(expected,self.raw(original,p.DECODED,p.DECODED_BYTES))
        baseline=original.executed.count
        # Execute actual self-authored MISS addon: cached pristine must be separate.
        groups={};dst=p.DECODED
        for idx,_,_,n,_ in p.GROUPS:groups[idx]=dst;dst+=n
        blob,aa=miss.generate(0x80300000,{i:groups[i]for i in (0,1,2,3)})
        m.code.update(words(blob,0x80300000));m.memory.update({0x80300000+i:b for i,b in enumerate(blob)})
        m.r[31]=STOP;m.pc=0x80300000;m.next_pc=m.pc+4
        while m.pc!=STOP:m.step()
        self.assertNotEqual(self.raw(m,p.DECODED,p.DECODED_BYTES),expected)
        warm=self.run_call(m);self.assertEqual(warm[0],0);self.assertEqual(m.r[2],1)
        self.assertEqual(self.raw(m,p.DECODED,p.DECODED_BYTES),expected)
        self.assertEqual(self.raw(m,p.PACKED,p.PREFIX),original_tests.AssetTests.source)
        self.assertLess(warm[1],cold[1]);print('asset-cache cost baseline/cold/warm',baseline,cold,warm)
    def test_corruption_recovers_native(self):
        m,_,_=self.fixture();self.run_call(m);m.put(CD+123,m.get(CD+123,1)^1,1)
        self.assertEqual(self.run_call(m)[0],5);self.assertEqual(m.r[2],1);self.assertEqual(m.get(CS),1)
        m.put(p.SOURCE,m.get(p.SOURCE,1)^1,1)
        self.assertEqual(self.run_call(m)[0],0);self.assertEqual(m.r[2],0);self.assertEqual(m.get(CS),0)
    def test_owner_and_epoch_invalid(self):
        m,_,_=self.fixture();self.run_call(m)
        for adr in (ROOT,GEN,EPOCH):
            m.put(adr,m.get(adr)+1);self.assertEqual(self.run_call(m)[0],5);self.assertEqual(m.get(CS),1)
        for epoch in (0,0xffffffff):
            m.put(EPOCH,epoch);self.assertEqual(self.run_call(m)[0],5);self.assertEqual(m.r[2],1);self.assertEqual(m.get(CS),0)
    def test_context_drift_does_not_publish_or_forge_return(self):
        m,_,_=self.fixture();changed=[False]
        def inject(m):
            if m.pc==p.NATIVE and not changed[0]:m.put(GEN,8);changed[0]=True
        self.assertEqual(self.run_call(m,inject=inject)[0],5);self.assertEqual(m.r[2],1);self.assertEqual(m.get(CS),0)
    def test_warm_context_drift_and_original_failure(self):
        m,_,_=self.fixture();self.run_call(m);changed=[False]
        _,pa=p.generate()
        def drift(m):
            if m.pc==pa.labels['crc'] and not changed[0]:m.put(ROOT,0x80072544);changed[0]=True
        self.assertEqual(self.run_call(m,inject=drift)[0],5)
        self.assertEqual(m.r[2],1);self.assertEqual(m.get(CS),0)
        m,_,_=self.fixture()
        def badreturn(m):
            if m.pc==pa.labels['decode0']+8:m.r[2]^=1
        self.assertEqual(self.run_call(m,inject=badreturn)[0],1)
        self.assertEqual(m.r[2],0);self.assertEqual(m.get(CS),0)
    def test_busy_and_arguments(self):
        for adr in (CS+c.BUSY,p.STATE+4):
            m,_,_=self.fixture();m.put(adr,1);self.assertEqual(self.run_call(m)[0],0);self.assertEqual(m.r[2],0)
            self.assertEqual(m.get(adr),1)
            self.assertTrue(all(0x801ff000-c.FRAME<=a<0x801ff000 for a,_,_ in m.writes))
        for kw in ({'source':0xffffffff},{'n':p.PREFIX-1}):
            m,_,_=self.fixture();self.assertEqual(self.run_call(m,**kw)[0],0);self.assertEqual(m.r[2],0);self.assertEqual(m.get(CS),0)
    def test_explicit_reset_retains_busy_and_nested_context_change(self):
        m,a,_=self.fixture();self.run_call(m);m.put(CS+c.BUSY,1)
        self.run_call(m,entry=a.labels['reset'])
        self.assertEqual(m.get(CS),0);self.assertEqual(m.get(CS+c.BUSY),1)
        m.put(CS+c.BUSY,0);changed=[False]
        def reset_during_decode(m):
            if m.pc==p.NATIVE and not changed[0]:
                changed[0]=True
                pc,nxt,ra=m.pc,m.next_pc,m.r[31]
                stop=0x80fff000;m.r[31]=stop;m.pc=a.labels['reset'];m.next_pc=m.pc+4
                while m.pc!=stop:m.step()
                self.assertEqual(m.get(CS+c.BUSY),1)
                m.pc,m.next_pc,m.r[31]=pc,nxt,ra
                m.put(GEN,m.get(GEN)+1)
        self.assertEqual(self.run_call(m,inject=reset_during_decode)[0],5)
        self.assertEqual(m.r[2],1);self.assertEqual(m.get(CS),0)
    def test_alias_bounds(self):
        _,_,kw=self.fixture()
        for changes in ({'cache_data':p.DECODED},{'cache_data':0x807ff000},{'cache_state':p.STATE},{'gen_field':CS},{'map_epoch_field':ROOT}):
            with self.assertRaises(ValueError):c.generate(BASE,p.ENTRY,p.ENTRY+100,**(kw|changes))
if __name__=='__main__':unittest.main()
