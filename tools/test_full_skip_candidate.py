# SPDX-License-Identifier: MIT
"""Source-only native cold-init and exact private input bundle checks."""
import unittest,struct,tempfile
from pathlib import Path
import skip_full_resident as full
import skip_component_layout as layout
import map_postdecode_hook as post
from native_mips import Machine,words
from resident_loader import R
ROOT=Path(__file__).resolve().parents[1]
class FullTests(unittest.TestCase):
    def init_case(self,failed=None):
        code,manifest=full.generate();self.assertEqual((code,manifest),full.generate())
        m=Machine(words(code,layout.CODE),manifest['init_entry'])
        m.memory.update({layout.CODE+i:b for i,b in enumerate(code)})
        for p in range(layout.CODE_END,layout.END,4):m.put(p,0xa5a5a5a5)
        sp=0x801ff000;stop=0x80002000;m.r[R['sp']]=sp;m.r[R['ra']]=stop;before=list(m.r)
        count=0
        while m.pc!=stop:
            if failed is not None and m.pc==manifest['init_calls'][failed]:
                m.r[2]=0;m.pc=m.r[31];m.next_pc=m.pc+4;continue
            m.step();count+=1
            self.assertLess(count,250000)
        self.assertEqual(m.r[2],0 if failed is not None else 1)
        for r in ['s'+str(i)for i in range(8)]+['gp','fp','ra','sp']:self.assertEqual(m.r[R[r]],before[R[r]])
        self.assertTrue(all(layout.CODE_END<=p<layout.END or sp-256<=p<sp for p,*_ in m.writes))
        if failed is None:
            _,script,_=layout.generate();expected=bytearray(layout.END-layout.CODE_END)
            off=layout.ADDR['scripts']-layout.CODE_END;expected[off:off+len(script)]=script
            struct.pack_into('<I',expected,layout.ADDR['postdecode']-layout.CODE_END+post.KEY,post.MAGIC)
            self.assertEqual(bytes(m.get(p,1)for p in range(layout.CODE_END,layout.END)),expected)
        return manifest
    def test_actual_cold_initialization(self):self.init_case()
    def test_initializer_failure_propagates(self):
        for n in range(4):self.init_case(n)
    def test_loader_publication_fault_regression(self):
        from test_resident_loader import run_cases
        self.assertEqual(run_cases()['status'],'PASS')
    def test_private_exact_contract_and_bundle(self):
        original=ROOT/'private/inputs/main/identity/BOOT.bin';mp=ROOT/'private/research/battle/main_MAP.decompressed'
        if not original.exists() or not mp.exists():self.skipTest('Private original BOOT/MAP unavailable')
        from build_full_skip_candidate import build
        from resident_loader import sha
        orig=original.read_bytes();target=bytearray(orig);target[0x22f0]=8
        core,c,m=full.contract(orig,bytes(target),mp.read_bytes())
        self.assertEqual(len(c['patches']),13)
        self.assertEqual({p[0] for p in c['patches']},{0x800c9fd0,0x800c9fd4,0x800b6e98,0x800b6e9c,0x800b6b90,0x800b6b94,0x800b6d3c,0x800b6d40,0x800bf2a8,0x800bf2ac,post.CALLSITE,0x80031b84,0x800fcfac})
        self.assertEqual(c['aux_sha256'],sha(core));self.assertEqual(c['init_entry'],m['init_entry'])
        self.assertEqual(c['metadata_ranges'],[(0x80210000,0x80220000)])
        for bad in [(b'bad',bytes(target),mp.read_bytes()),(orig,orig,mp.read_bytes()),(orig,bytes(target),b'bad')]:
            with self.assertRaises(ValueError):full.contract(*bad)
        # private temporary artifacts only; no original asset is emitted in repository
        with tempfile.TemporaryDirectory(dir=ROOT/'private') as td:
            out=Path(td)/'candidate';report=build(original,mp,out)
            self.assertEqual((out/'NEWCORE.BIN').read_bytes(),core)
            self.assertFalse(report['runtime_verified']);self.assertFalse(report['media_created'])
            with self.assertRaises((ValueError,FileExistsError)):build(original,mp,out)
            bad=Path(td)/'badmap';bad.write_bytes(b'bad')
            absent=Path(td)/'absent'
            with self.assertRaises(ValueError):build(original,bad,absent)
            self.assertFalse(absent.exists())
if __name__=='__main__':unittest.main()
