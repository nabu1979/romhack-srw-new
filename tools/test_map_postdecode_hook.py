# SPDX-License-Identifier: MIT
"""Exact-original decoder/loader model. CD and BIOS cache behavior are explicit
services; cache coherency and live overlay execution are NOT modelled."""
import hashlib,unittest,zlib
from native_mips import Machine,words
from test_map_decode_cache import BOOT,PACKED_FILE,DECODED_FILE,ORIGINAL_SHA,SP,STOP,Count
from lzb import decode
import map_postdecode_hook as p
class HiLoMachine(Machine):
    def step(self):
        w=self.code[self.pc]
        if w>>26==0 and w&63 in (17,19):
            assert self.pending_load is None
            value=self.r[(w>>21)&31]
            if w&63==17:self.hi=value
            else:self.lo=value
            self.executed.append(self.pc);self.pc,self.next_pc=self.next_pc,self.next_pc+4
        else:super().step()
class BuilderTests(unittest.TestCase):
    def test_mthi_mtlo_adapter(self):
        r=[0]*32;r[4]=0x12345678;r[5]=0x87654321
        m=HiLoMachine({0:(4<<21)|17,4:(5<<21)|19},0,r);m.step();m.step()
        self.assertEqual((m.hi,m.lo),(r[4],r[5]))
    def test_determinism_and_layout(self):
        self.assertEqual(p.generate()[0],p.generate()[0])
        for kw in ({'base':0x80100000},{'state':0x80210001},{'player_target':0x801381CC},{'player_target':p.BASE}):
            with self.assertRaises(ValueError):p.generate(**kw)

@unittest.skipUnless(BOOT.is_file() and PACKED_FILE.is_file() and DECODED_FILE.is_file(),'private exact originals unavailable')
class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boot=BOOT.read_bytes();cls.packed=PACKED_FILE.read_bytes();cls.decoded=DECODED_FILE.read_bytes()
        assert hashlib.sha256(cls.boot).hexdigest()==ORIGINAL_SHA
        assert hashlib.sha256(cls.packed).hexdigest()=='775c29bd79817f4d45f0c486cf9deef0d85be43463272bfb3fb7467c6f0b3545'
        assert hashlib.sha256(cls.decoded).hexdigest()=='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
        cls.native=words(cls.boot[2048:],0x80030000)
        assert cls.native[p.CALLSITE]==p.PREIMAGE and cls.native[p.CALLSITE+4]==p.DELAY
        assert [cls.native[p.FLUSH+i*4]for i in range(3)]==[0x240A00A0,0x01400008,0x24090044]
    def machine(self,patched=True,current=2):
        blob,a=p.generate();code=dict(self.native);code.update(words(blob,p.BASE))
        if patched:code[p.CALLSITE]=(3<<26)|((a.labels['entry']>>2)&0x3ffffff)
        r=[0x12340000+i for i in range(32)];r[0]=0;r[29]=SP;r[31]=STOP
        m=HiLoMachine(code,0x800BE828,r);m.hi=0x11223344;m.lo=0x55667788
        m.executed=Count();m.writes=Count();m.memory.update({p.BASE+i:v for i,v in enumerate(blob)})
        for addr,value in ((0x80030A6C,p.DESTINATION),(0x80030A78,p.DESTINATION+p.DECODED_LENGTH),(0x80030A7C,0x5B30),
               (0x800785EC,0),(0x800FE2D0,0x20),(0x8010289C,current)):
            m.put(addr,value)
        for off in range(0,p.STATE_BYTES,4):m.put(p.STATE+off,0)
        m.put(p.STATE+p.KEY,p.MAGIC)
        return m,a
    def run_loader(self,m,a,packed=None,corrupt_output=False):
        packed=self.packed if packed is None else packed
        reads=native=flush=0;post=None;start_count=m.executed.count
        while m.pc!=STOP:
            self.assertLess(m.executed.count-start_count,20000000)
            if m.pc==0x80032A18:
                reads+=1;self.assertEqual(m.r[4:6],[8,p.SOURCE])
                for i,v in enumerate(packed):m.put(p.SOURCE+i,v,1)
                m.r[2]=p.SOURCE;m.pc=m.r[31];m.next_pc=m.pc+4
            elif m.pc==0xa0:
                self.assertEqual(m.r[9],0x44);flush+=1
                self.assertEqual(m.get(p.STATE+p.READY),0)
                self.assertEqual(m.get(p.PATCH),(2<<26)|((0x80204000>>2)&0x3ffffff));self.assertEqual(m.get(p.PATCH+4),0)
                return_pc=m.r[31]
                # Deliberately clobber every GPR exceptzero/SP/RA and HI/LO.
                # Hardware I-cache effects are explicitly NOT simulated.
                for i in range(1,32):
                    if i not in (29,31):m.r[i]=0xaabb0000+i
                m.hi=0xdeadbeef;m.lo=0xcafebabe
                m.pc=return_pc;m.next_pc=m.pc+4
            else:
                if m.pc==p.NATIVE:native+=1
                if m.pc==a.labels['post_native']:
                    self.assertEqual(m.get(p.STATE+p.READY),0)
                    if corrupt_output:m.put(p.DESTINATION,m.get(p.DESTINATION,1)^1,1)
                if m.pc==p.RETURN:post=(list(m.r),m.hi,m.lo)
                m.step()
        self.assertFalse(m.load_hazards)
        return (reads,native,flush),post
    def test_exact_patch_flush_full_abi_and_fresh_reload(self):
        baseline,ba=self.machine(False);counts,post=self.run_loader(baseline,ba)
        m,a=self.machine();actual,hookpost=self.run_loader(m,a)
        self.assertEqual(counts,(1,1,0));self.assertEqual(actual,(1,1,1));self.assertEqual(hookpost,post)
        self.assertEqual(m.r,baseline.r);self.assertEqual((m.hi,m.lo),(baseline.hi,baseline.lo))
        self.assertEqual(m.get(p.STATE+p.READY),1);self.assertEqual(m.get(p.STATE+p.BUSY),0)
        # Same-ID preserves existing patch/readiness without any decode/flush.
        m.pc=0x800BE828;m.next_pc=m.pc+4;m.r[31]=STOP
        same,_=self.run_loader(m,a);self.assertEqual(same,(0,0,0));self.assertEqual(m.get(p.STATE+p.READY),1)
        # Fresh cross-overlay load always decodes and republishes after flush.
        m.put(0x8010289C,2);m.put(p.PATCH,0xdeadbeef);m.put(p.PATCH+4,0xdeadbeef)
        m.pc=0x800BE828;m.next_pc=m.pc+4;m.r[31]=STOP
        again,_=self.run_loader(m,a);self.assertEqual(again,(1,1,1));self.assertEqual(m.get(p.STATE+p.READY),1)
    def test_valid_unknown_packed_crc_decodes_but_never_patches(self):
        variant=None
        for index in range(len(self.packed)-1,len(self.packed)-200,-1):
            b=bytearray(self.packed);b[index]^=1
            try:d=decode(bytes(b))
            except Exception:continue
            at=p.PATCH-p.DESTINATION
            if len(d.data)==p.DECODED_LENGTH and d.consumed==len(b) and d.data[at:at+8]==self.decoded[at:at+8]:variant=bytes(b);break
        self.assertIsNotNone(variant)
        m,a=self.machine();m.put(p.STATE+p.READY,1)
        counts,_=self.run_loader(m,a,variant);self.assertEqual(counts,(1,1,0))
        self.assertEqual(m.get(p.STATE+p.READY),0);self.assertEqual(m.get(p.STATE+p.BUSY),0)
        self.assertEqual(tuple(m.get(p.PATCH+i*4)for i in range(2)),p.PAIR)
    def test_decoded_crc_failure_preserves_unpatched_output(self):
        m,a=self.machine();m.put(p.STATE+p.READY,1)
        counts,_=self.run_loader(m,a,corrupt_output=True)
        self.assertEqual(counts,(1,1,0));self.assertEqual(m.get(p.STATE+p.READY),0)
        self.assertEqual(m.get(p.STATE+p.BUSY),0)
        self.assertEqual(tuple(m.get(p.PATCH+i*4)for i in range(2)),p.PAIR)

    def test_cold_init_clears_readiness(self):
        m,a=self.machine();m.put(p.STATE+p.READY,1);m.put(p.STATE+p.BUSY,1)
        m.pc=a.labels['init'];m.next_pc=m.pc+4;m.r[31]=STOP
        for _ in range(100):
            if m.pc==STOP:break
            m.step()
        else:raise AssertionError('init budget')
        self.assertEqual(m.get(p.STATE+p.READY),0);self.assertEqual(m.get(p.STATE+p.BUSY),0);self.assertEqual(m.get(p.STATE+p.KEY),p.MAGIC)
if __name__=='__main__':unittest.main()
