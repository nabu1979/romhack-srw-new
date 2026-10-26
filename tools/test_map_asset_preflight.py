# SPDX-License-Identifier: MIT
"""Private exact-original decoder tests; no GPU/frame/gameplay claims."""
import hashlib,sys,unittest
from pathlib import Path
from native_mips import Machine,words
from verify_lzb_native import Trace
from lzb import decode
import map_asset_preflight as p
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'private/research/battle'))
from research import extract
STOP=0x80fffff0
BOOT_SHA='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
PREFIX_SHA='ec968ffea11bce5af8309143ce5ef5374fd6a0185a708e55466776b6514f581b'
class Writes:
    def __init__(self):self.count=0
    def append(self,item):
        addr,n,_=item;self.count+=1
        assert any(lo<=addr<addr+n<=hi for lo,hi in ((p.STATE,p.STATE+32),(p.PACKED,p.PACKED+p.PREFIX),(p.DECODED,p.DECODED+p.DECODED_BYTES),(p.GLOBALS,p.GLOBALS+20))),hex(addr)
class AssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=ROOT/'private/inputs/main/identity/BOOT.bin'
        if not path.exists():raise unittest.SkipTest('private originals unavailable')
        boot=path.read_bytes();assert hashlib.sha256(boot).hexdigest()==BOOT_SHA
        off=p.NATIVE-0x80030000+0x800;cls.decoder=boot[off:off+772]
        assert hashlib.sha256(cls.decoder).hexdigest()=='2b070d05d7005adc573b522660860d897ffaea08138a752b56a8f435ade8ea1d'
        cls.source=extract('main','MAP/ANIME.DAT')[:p.PREFIX]
        assert hashlib.sha256(cls.source).hexdigest()==PREFIX_SHA
    def run_case(self,corrupt=None,available=p.PREFIX,source=p.SOURCE,busy=0,inject_bad_length=False, inject_bad_output=False, inject_bad_global=False):
        blob,a=p.generate();code=words(blob,p.ENTRY);code.update(words(self.decoder,p.NATIVE))
        r=[0x12340000+i for i in range(32)];r[0]=0;r[4]=source;r[5]=available;r[31]=STOP
        m=Machine(code,p.ENTRY,r);m.executed=Trace();m.writes=Writes()
        m.memory.update({p.ENTRY+i:v for i,v in enumerate(blob)})
        raw=bytearray(self.source)
        if corrupt is not None:raw[corrupt]^=1
        m.memory.update({p.SOURCE+i:v for i,v in enumerate(raw)})
        for off in range(0,32,4):m.put(p.STATE+off,0)
        m.put(p.STATE,1);m.put(p.STATE+4,busy)
        prior=[0xdead1000+i for i in range(5)]
        for i,v in enumerate(prior):m.put(p.GLOBALS+i*4,v)
        native_calls=0;injected=False
        return0=a.labels['decode0']+8
        while m.pc!=STOP:
            if m.executed.count>5_000_000:raise AssertionError('instruction budget')
            if m.pc==p.NATIVE:native_calls+=1
            if m.pc==return0 and not injected:
                if inject_bad_length:m.r[2]^=1
                if inject_bad_output:m.put(p.DECODED,m.get(p.DECODED,1)^1,1)
                if inject_bad_global:m.put(p.GLOBALS,m.get(p.GLOBALS)^4)
                injected=True
            m.step()
        self.assertFalse(m.load_hazards)
        self.assertEqual([m.get(p.GLOBALS+i*4) for i in range(5)],prior)
        self.assertEqual(bytes(m.get(p.SOURCE+i,1)for i in range(p.PREFIX)),raw)
        self.assertEqual(m.r[16:32],r[16:32])
        self.assertEqual(m.get(p.STATE+4),busy)
        return m,native_calls
    def test_exact_five_groups_native_decode_and_restore(self):
        m,calls=self.run_case();self.assertEqual(calls,5);self.assertEqual(m.r[2],1);self.assertEqual(m.get(p.STATE),1)
        dst=p.DECODED
        for _,off,n,size,_ in p.GROUPS:
            expected=decode(self.source[off:off+n]).data
            self.assertEqual(len(expected),size)
            self.assertEqual(bytes(m.get(dst+i,1)for i in range(size)),expected);dst+=size
    def test_corrupt_prefix_rejected_before_native(self):
        for off in (0,p.PREFIX-1):
            m,calls=self.run_case(corrupt=off);self.assertEqual(calls,0);self.assertEqual(m.r[2],0);self.assertEqual(m.get(p.STATE),0)
    def test_bounds_and_wrong_source_before_read(self):
        for kw in ({'available':p.PREFIX-1},{'source':0xffffffff}):
            m,calls=self.run_case(**kw);self.assertEqual(calls,0);self.assertEqual(m.get(p.STATE),0)
        for kw in ({'packed_capacity':p.PREFIX-1},{'packed_capacity':0x6000},{'decoded_capacity':p.DECODED_BYTES-1},{'decoded_capacity':0xffffffff}):
            with self.assertRaises(ValueError):p.generate(**kw)
    def test_native_bad_return_restores_globals_no_publish(self):
        m,calls=self.run_case(inject_bad_length=True);self.assertEqual(calls,1);self.assertEqual(m.r[2],0);self.assertEqual(m.get(p.STATE),0)
    def test_bad_output_or_bookkeeping_rejected_and_restored(self):
        for kw in ({'inject_bad_output':True},{'inject_bad_global':True}):
            m,calls=self.run_case(**kw);self.assertEqual(calls,1);self.assertEqual(m.r[2],0);self.assertEqual(m.get(p.STATE),0)
    def test_busy_does_not_disturb_existing_owner(self):
        m,calls=self.run_case(busy=1);self.assertEqual(calls,0);self.assertEqual(m.r[2],0);self.assertEqual(m.get(p.STATE),1);self.assertEqual(m.writes.count,0)
if __name__=='__main__':unittest.main()
