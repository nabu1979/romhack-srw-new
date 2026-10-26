# SPDX-License-Identifier: MIT
"""Synthetic native MAP-wrapper differential; CD I/O is an explicit stub.
No gameplay/CD timing claim. Native decoder and cache/CRC instructions execute.
"""
import hashlib
from pathlib import Path
import unittest
import zlib
from native_mips import Machine, words
import map_decode_cache as c
from resident_loader import ORIGINAL_SHA

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
PACKED_FILE=ROOT/'private/research/battle/main_MAP.LZB'
DECODED_FILE=ROOT/'private/research/battle/main_MAP.decompressed'
STOP=0x81234560
SP=0x801FF000

class Count:
    def __init__(self):self.count=0
    def append(self,*_):self.count+=1


def core_machine(entry=None):
    blob,a=c.generate();m=Machine(words(blob,c.DEFAULT_BASE),entry or a.labels['entry'])
    for i,v in enumerate(blob):m.put(c.DEFAULT_BASE+i,v,1)
    return m,a


class GeneratorTests(unittest.TestCase):
    def test_range_and_crc(self):
        with self.assertRaises(ValueError):c.generate(0x8020FFF0)
        with self.assertRaises(ValueError):c.generate(0x80100000)
        for length in (0,1,2,3,4,5,15,16,257,2048):
            m,a=core_machine();m.pc=a.labels['crc32'];m.next_pc=m.pc+4
            data=bytes((i*73+31)&255 for i in range(length))
            for i,v in enumerate(data):m.put(c.SOURCE+i,v,1)
            m.r[4],m.r[5],m.r[31]=c.SOURCE,length,STOP
            for _ in range(100000):
                if m.pc==STOP:break
                m.step()
            else:self.fail('CRC budget')
            self.assertEqual(m.r[2],zlib.crc32(data))
            self.assertFalse(m.load_hazards)

    def test_initializer_bounds_and_abi(self):
        m,a=core_machine();m.pc=a.labels['init'];m.next_pc=m.pc+4
        m.r=[0x12340000+i for i in range(32)];m.r[0]=0;m.r[29]=SP;m.r[31]=STOP
        before=list(m.r)
        for addr in range(c.STATE-4,c.STATE_END+4,4):m.put(addr,0xDEADBEEF)
        for _ in range(2000):
            if m.pc==STOP:break
            m.step()
        self.assertEqual(m.pc,STOP)
        before[2]=1;self.assertEqual(m.r,before)
        self.assertEqual(m.get(c.STATE),c.MAGIC)
        self.assertTrue(all(m.get(p)==0 for p in range(c.STATE+4,c.STATE_END,4)))
        self.assertEqual(m.get(c.STATE-4),0xDEADBEEF)
        self.assertEqual(m.get(c.STATE_END),0xDEADBEEF)
        self.assertFalse(m.load_hazards)


@unittest.skipUnless(BOOT.is_file() and PACKED_FILE.is_file() and DECODED_FILE.is_file(),
                     'private exact inputs unavailable')
class NativeMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boot=BOOT.read_bytes();cls.packed=PACKED_FILE.read_bytes();cls.decoded=DECODED_FILE.read_bytes()
        assert hashlib.sha256(cls.boot).hexdigest()==ORIGINAL_SHA
        assert hashlib.sha256(cls.packed).hexdigest()=='775c29bd79817f4d45f0c486cf9deef0d85be43463272bfb3fb7467c6f0b3545'
        assert hashlib.sha256(cls.decoded).hexdigest()=='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
        assert zlib.crc32(cls.packed)==c.PACKED_CRC and zlib.crc32(cls.decoded)==c.DECODED_CRC
        cls.code={}
        for start,end in ((0x800BE828,0x800BE888),(0x800322F4,0x80032340),(c.NATIVE,0x800DC874)):
            off=start-0x80030000+2048
            cls.code.update(words(cls.boot[off:off+end-start],start))
        assert cls.code[c.CALLSITE]==c.PREIMAGE and cls.code[c.CALLSITE+4]==c.DELAY

    def machine(self,patched=True,current=2):
        m,a=core_machine();m.code.update(self.code)
        if patched:m.code[c.CALLSITE]=(3<<26)|((a.labels['entry']>>2)&0x3FFFFFF)
        m.pc=0x800BE828;m.next_pc=m.pc+4
        m.r=[0x12340000+i for i in range(32)];m.r[0]=0;m.r[29]=SP;m.r[31]=STOP
        for p,v in ((0x80030A6C,c.DESTINATION),(0x80030A78,c.DESTINATION+c.DECODED_LENGTH),
                    (0x80030A7C,0x5B30),(0x800785EC,0),(0x800FE2D0,0x20),(0x8010289C,current)):
            m.put(p,v)
        for p in range(c.STATE,c.STATE_END,4):m.put(p,0)
        m.put(c.STATE,c.MAGIC)
        m.executed=Count();m.writes=Count()
        return m,a

    def run_wrapper(self,m,budget=20000000):
        reads=0;native=0
        while m.pc!=STOP:
            self.assertLess(m.executed.count,budget)
            if m.pc==0x80032A18:
                reads+=1
                self.assertEqual(m.r[4:6],[8,c.SOURCE])
                for i,v in enumerate(self.packed):m.put(c.SOURCE+i,v,1)
                # Distinct nonzero sector padding; not part of content identity.
                for i in range(len(self.packed),122880):m.put(c.SOURCE+i,0xA5,1)
                m.r[2]=c.SOURCE;m.pc=m.r[31];m.next_pc=m.pc+4
            else:
                if m.pc==c.NATIVE:native+=1
                m.step()
        self.assertFalse(m.load_hazards)
        return reads,native,m.executed.count

    def clean(self,m):
        # Explicit extra effects: resident metadata, cache image, and freed
        # helper stack frame below the original MAP wrapper frame.
        return {p:v for p,v in m.memory.items() if not (
            c.STATE<=p<c.STATE_END or c.DECODED<=p<c.DECODED+c.DECODED_LENGTH
            or SP-24-c.FRAME<=p<SP-24)}

    def test_actual_native_miss_hit_and_cost(self):
        baseline,_=self.machine(False)
        br=self.run_wrapper(baseline)
        miss,a=self.machine()
        mr=self.run_wrapper(miss)
        self.assertEqual(miss.r,baseline.r)
        self.assertEqual(self.clean(miss),self.clean(baseline))
        self.assertEqual(miss.get(c.STATE+c.VALID),1)
        self.assertEqual(miss.get(c.STATE+c.BUSY),0)
        self.assertEqual(bytes(miss.get(c.DECODED+i,1)for i in range(c.DECODED_LENGTH)),self.decoded)
        hit,_=self.machine()
        hit.put(c.STATE+c.VALID,1)
        for i,v in enumerate(self.decoded):hit.put(c.DECODED+i,v,1)
        hr=self.run_wrapper(hit)
        self.assertEqual(hit.r,baseline.r)
        self.assertEqual(self.clean(hit),self.clean(baseline))
        self.assertEqual((br[:2],mr[:2],hr[:2]),((1,1),(1,1),(1,0)))
        self.assertEqual(hit.get(c.STATE+c.BUSY),0)
        print('\nMAP_CACHE_NATIVE_COUNTS',{'baseline':br,'cold_miss':mr,'warm_hit':hr,
              'scope':'synthetic native instructions incl original MAP+BSS, CD read stub not counted; not wall time'},flush=True)

    def test_same_id_live_overlay_and_bss_untouched_contract(self):
        m,_=self.machine(True,current=1);n,_=self.machine(False,current=1)
        for machine in (m,n):
            machine.put(c.DESTINATION,0xDEADBEEF)
            for p in range(c.DESTINATION+c.DECODED_LENGTH,c.DESTINATION+c.DECODED_LENGTH+0x5B30,4):
                machine.put(p,0xA5A5A5A5)
        self.assertEqual(self.run_wrapper(m)[:2],(0,0));self.run_wrapper(n)
        self.assertEqual(m.r,n.r);self.assertEqual(m.memory,n.memory)
        self.assertEqual(m.get(c.DESTINATION),0xDEADBEEF)
        self.assertEqual(m.get(c.DESTINATION+c.DECODED_LENGTH),0)

    def test_guards_fall_back_before_native_decoder(self):
        for case in ('busy','active','mode','read_failed','caller','destination','layout','key','sameid'):
            m,a=self.machine();m.pc=a.labels['entry'];m.next_pc=m.pc+4
            m.r[4],m.r[5],m.r[2],m.r[16],m.r[31]=c.SOURCE,c.DESTINATION,c.SOURCE,1,c.RETURN
            if case=='busy':m.put(c.STATE+c.BUSY,1)
            if case=='active':m.put(0x800785EC,1)
            if case=='mode':m.put(0x800FE2D0,0)
            if case=='read_failed':m.r[2]=0
            if case=='caller':m.r[31]=0x800BE8C0
            if case=='destination':m.r[5]=0x80120000
            if case=='layout':m.put(0x80030A7C,0)
            if case=='key':m.put(c.STATE,0)
            if case=='sameid':m.put(0x8010289C,1)
            registers=list(m.r);state=bytes(m.get(c.STATE+i,1)for i in range(256))
            for _ in range(2000):
                if m.pc==c.NATIVE:break
                m.step()
            self.assertEqual(m.pc,c.NATIVE);self.assertEqual(m.r,registers)
            self.assertEqual(bytes(m.get(c.STATE+i,1)for i in range(256)),state)
            self.assertFalse(m.load_hazards)

    def test_corruption_paths_with_explicit_crc_stub(self):
        # CRC implementation itself is checked against zlib above; this small
        # test injects CRC outcomes to isolate invalidation/fallback flow.
        for kind in ('input','cached_output'):
            m,a=self.machine();m.pc=a.labels['entry'];m.next_pc=m.pc+4
            m.r[4],m.r[5],m.r[2],m.r[16],m.r[31]=c.SOURCE,c.DESTINATION,c.SOURCE,1,c.RETURN
            m.put(c.STATE+c.VALID,1)
            registers=list(m.r);calls=0
            for _ in range(3000):
                if m.pc==c.NATIVE:break
                if m.pc==a.labels['crc32']:
                    calls+=1
                    m.r[2]=0 if kind=='input' or calls==2 else c.PACKED_CRC
                    m.pc=m.r[31];m.next_pc=m.pc+4
                else:m.step()
            self.assertEqual(m.pc,c.NATIVE)
            self.assertEqual(m.get(c.STATE+c.VALID),0)
            self.assertEqual(m.get(c.STATE+c.BUSY),0 if kind=='input' else 1)
            self.assertEqual(m.r[4:6],registers[4:6])
            self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
