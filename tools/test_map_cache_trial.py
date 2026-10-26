# SPDX-License-Identifier: MIT
"""Combined resident builder checks; private input, no media or delivery."""
from pathlib import Path
import struct
import tempfile
import unittest

from build_map_cache_trial import compose,build,PACKED_SHA,MAP_SHA,SHIM
from native_mips import Machine,words
from resident_loader import ORIGINAL_SHA,MEM8_SHA,sha
import skip_single_press as skip
import map_decode_cache as cache

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
PACKED=ROOT/'private/research/battle/main_MAP.LZB'
DECODED=ROOT/'private/research/battle/main_MAP.decompressed'
STOP=0x81234560
SP=0x801FF000


class RejectionTests(unittest.TestCase):
    def test_bad_original_no_output(self):
        with self.assertRaisesRegex(ValueError,'original BOOT'):compose(b'unknown',b'',b'')
        with tempfile.TemporaryDirectory()as tmp:
            p=Path(tmp)/'private';p.mkdir();source=p/'original';source.write_bytes(b'unknown')
            packed=p/'packed';packed.write_bytes(b'unknown');decoded=p/'decoded';decoded.write_bytes(b'unknown')
            with self.assertRaises(ValueError):build(source,packed,decoded,p/'output')
            self.assertFalse((p/'output').exists())


@unittest.skipUnless(BOOT.is_file()and PACKED.is_file()and DECODED.is_file(),'private originals unavailable')
class CombinedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=BOOT.read_bytes();cls.packed=PACKED.read_bytes();cls.decoded=DECODED.read_bytes()
        assert sha(cls.original)==ORIGINAL_SHA
        assert sha(cls.packed)==PACKED_SHA and sha(cls.decoded)==MAP_SHA
        cls.blobs,cls.report=compose(cls.original,cls.packed,cls.decoded)

    def test_deterministic_exact_guards_and_contract(self):
        blobs,report=compose(self.original,self.packed,self.decoded)
        self.assertEqual(blobs,self.blobs);self.assertEqual(report,self.report)
        for original,packed,decoded in [(self.original[:-1],self.packed,self.decoded),
                                        (self.original,self.packed+b'\0',self.decoded),
                                        (self.original,self.packed,self.decoded+b'\0')]:
            with self.assertRaises(ValueError):compose(original,packed,decoded)
        self.assertEqual(report['mode'],'single_press_plus_map_decode_cache')
        for flag in ('delivered','media_generated','gameplay_verified'):self.assertIs(report[flag],False)
        self.assertIs(report['native_cd_reads_preserved'],True)
        self.assertEqual(set(blobs),{'NEWBOOT.EXE','NEWCORE.BIN','SLPS_005.50'})
        for name,data in blobs.items():
            self.assertEqual(report['artifacts'][name],{'bytes':len(data),'sha256':sha(data)})
        self.assertEqual(sha(blobs['SLPS_005.50']),MEM8_SHA)
        self.assertEqual(len(blobs['NEWCORE.BIN']),65536)
        self.assertEqual(report['loader_contract']['init_entry'],SHIM)

    def test_preimages_jal_delay_and_nonoverlapping_ownership(self):
        c=self.report['loader_contract'];target=self.blobs['SLPS_005.50']
        self.assertEqual(len(c['patches']),13)
        self.assertEqual(len({p[0]for p in c['patches']}),13)
        applied=bytearray(target)
        for address,before,after in c['patches']:
            offset=2048+address-0x80030000
            self.assertEqual(struct.unpack_from('<I',target,offset)[0],before)
            self.assertEqual(struct.unpack_from('<I',self.original,offset)[0],before)
            struct.pack_into('<I',applied,offset,after)
        raw,asm=cache.generate()
        cache_patch=c['patches'][-1]
        self.assertEqual(cache_patch,(cache.CALLSITE,cache.PREIMAGE,
                         (3<<26)|((asm.labels['entry']>>2)&0x3FFFFFF)))
        delay_offset=2048+cache.CALLSITE+4-0x80030000
        self.assertEqual(struct.unpack_from('<I',applied,delay_offset)[0],cache.DELAY)
        self.assertNotIn(cache.CALLSITE+4,[p[0]for p in c['patches']])
        segments=sorted(self.report['core_segments'].values())
        for lo,hi in segments:self.assertTrue(skip.ENTRY<=lo<hi<=skip.ENTRY+65536)
        for left,right in zip(segments,segments[1:]):self.assertLessEqual(left[1],right[0])
        self.assertEqual(c['metadata_ranges'],[(skip.STATE,skip.STATE_END),(cache.STATE,cache.STATE_END)])
        self.assertEqual(c['data_ranges'],[(cache.DECODED,cache.PAYLOAD_END)])
        owners=sorted(tuple(r)for r in segments+c['metadata_ranges']+c['data_ranges'])
        for left,right in zip(owners,owners[1:]):self.assertLessEqual(left[1],right[0])
        self.assertEqual(self.blobs['NEWCORE.BIN'][asm.base-skip.ENTRY:asm.base-skip.ENTRY+len(raw)],raw)

    def init_machine(self,fail=None):
        regs=[0x12340000+i*0x101 for i in range(32)]
        regs[0],regs[29],regs[31]=0,SP,STOP
        m=Machine(words(self.blobs['NEWCORE.BIN'],skip.ENTRY),SHIM,regs)
        for lo,hi in [(skip.STATE,skip.STATE_END),(cache.STATE,cache.STATE_END)]:
            for addr in range(lo,hi,4):m.put(addr,0xA5A5A5A5)
        for addr in (cache.DECODED,cache.PAYLOAD_END-4):m.put(addr,0xDEADBEEF)
        _,sa=skip.generate();_,ca=cache.generate()
        if fail:
            address=(sa if fail=='first'else ca).labels['init']
            m.code[address]=0x03E00008;m.code[address+4]=0x34020000
        for _ in range(10000):
            if m.pc==STOP:return m,regs,sa,ca
            m.step()
        raise AssertionError('init instruction budget')

    def test_native_combined_initializer_abi_and_state(self):
        m,regs,sa,ca=self.init_machine()
        expected=list(regs);expected[2]=1
        self.assertEqual(m.r,expected)  # stronger than callee-saved ABI alone
        self.assertIn(sa.labels['init'],m.executed)
        self.assertIn(ca.labels['init'],m.executed)
        self.assertTrue(all(m.get(addr)==0 for addr in range(skip.STATE,skip.STATE_END,4)))
        for addr in range(cache.STATE,cache.STATE_END,4):
            self.assertEqual(m.get(addr),cache.MAGIC if addr==cache.STATE+cache.KEY else 0)
        self.assertFalse(m.load_hazards)
        self.assertEqual((m.lo,m.hi),(0,0))
        self.assertEqual(m.get(cache.DECODED),0xDEADBEEF)
        self.assertEqual(m.get(cache.PAYLOAD_END-4),0xDEADBEEF)
        for addr,size,value in m.writes:
            self.assertTrue(skip.STATE<=addr<skip.STATE_END or cache.STATE<=addr<cache.STATE_END
                            or SP-8-max(skip.FRAME,cache.FRAME)<=addr<SP)

    def test_native_first_and_second_init_failure_returns_rejection(self):
        for fail in ('first','second'):
            with self.subTest(fail=fail):
                m,regs,sa,ca=self.init_machine(fail)
                expected=list(regs);expected[2]=0
                self.assertEqual(m.r,expected)
                self.assertFalse(m.load_hazards)
                if fail=='first':
                    self.assertNotIn(ca.labels['init'],m.executed)
                    self.assertTrue(all(m.get(addr)==0xA5A5A5A5 for addr in range(skip.STATE,skip.STATE_END,4)))
                else:
                    self.assertIn(ca.labels['init'],m.executed)
                    self.assertTrue(all(m.get(addr)==0 for addr in range(skip.STATE,skip.STATE_END,4)))
                self.assertTrue(all(m.get(addr)==0xA5A5A5A5 for addr in range(cache.STATE,cache.STATE_END,4)))
                # Loader's existing publication gate accepts exactly v0=1;
                # this test exercises the composed shim, not BIOS/file I/O.
                self.assertNotEqual(m.r[2],1)

if __name__=='__main__':unittest.main()
