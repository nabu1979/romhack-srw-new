# SPDX-License-Identifier: MIT
import struct
import unittest
from pathlib import Path
import bgm_replacement as b


class ContainerTests(unittest.TestCase):
    def test_contiguous_roundtrip_and_rejections(self):
        parts = [b'ab', b'cdef', b'g']
        raw, rows = b.repack(parts)
        self.assertEqual(b.split_contiguous(raw, rows), parts)
        for bad in [[(0,2),(3,4)],[(0,0)],[(0,6)],[(0,8)]]:
            with self.assertRaises(ValueError): b.split_contiguous(raw,bad)
        with self.assertRaises(ValueError): b.repack([b''])

    def test_preimage_isolation(self):
        boot = bytes(4096)
        patch = dict(address=b.LOAD+16, old_hex='00000000', new_hex='01020304')
        modified = bytearray(boot); modified[0]=99
        result=b.apply_table_patches(modified,[patch])
        self.assertEqual(result[0],99)
        self.assertEqual(result[2064:2068],bytes([1,2,3,4]))
        self.assertEqual(result[2068:],boot[2068:])
        with self.assertRaises(ValueError): b.apply_table_patches(result,[patch])
        with self.assertRaises(ValueError): b.apply_table_patches(boot,[patch,patch])

    def test_seq_physical_events(self):
        header=b'pQES\0\0\0\1'+bytes.fromhex('01e007a1200402')
        seq=header+bytes.fromhex('00c00300903c64013d6400b0075000ff5107a12000ff2f00')
        result=b.inspect_sequence(seq)
        self.assertEqual(result['notes'],[(3,60),(3,61)])
        self.assertEqual(result['tempo_events'],[(1,500000)])
        for tail in ['00903c6400ff2f','00ff0100','00ff2f01','00c080']:
            with self.assertRaises(ValueError): b.inspect_sequence(header+bytes.fromhex(tail))

    def test_bank_bounds_and_program(self):
        raw=bytearray(32+2048+512+512+16)
        raw[:4]=b'pBAV'; struct.pack_into('<III',raw,4,7,0,len(raw))
        struct.pack_into('<HHH',raw,18,1,1,1)
        raw[32]=1;raw[2080+7]=127
        struct.pack_into('<HH',raw,2080+20,0,1)
        struct.pack_into('<H',raw,len(raw)-512-16+2,2)
        result=b.inspect_bank(raw)
        self.assertEqual(result['sample_bytes'],16)
        for offset,value in [(2080+22,2),(2080+20,1),(32,2)]:
            changed=bytearray(raw);changed[offset]=value
            with self.assertRaises(ValueError): b.inspect_bank(changed)


class PrivateIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=Path(__file__).resolve().parents[1]
        base=root/'private/inputs/srw3-v11'
        paths=[root/'private/inputs/main/identity/BOOT.bin',base/'new-original-bgm/BGM_SEQ.BIN',base/'new-original-bgm/BGM_VAB.BIN',base/'F_BGM.BIN']
        if not all(p.is_file() for p in paths): raise unittest.SkipTest('authorized private original inputs unavailable')
        cls.inputs=[p.read_bytes() for p in paths]
        cls.outputs,cls.report=b.build(*cls.inputs)

    def test_exact_pairs_and_all_other_songs(self):
        boot,seq,bank,source=self.inputs
        for kind,oldraw in [('seq',seq),('bank',bank)]:
            old=b.split_contiguous(oldraw,b.table(boot,b.TABLES[kind]))
            new=b.split_contiguous(self.outputs[kind],b.table(self.outputs['boot'],b.TABLES[kind]))
            for i in range(47):
                expected=b.source_pair(source,b.REPLACEMENTS[i])[kind=='bank'] if i in b.REPLACEMENTS else old[i]
                self.assertEqual(new[i],expected)
        self.assertEqual(len(self.report['all_47_request_tuples_per_archive']),94)
        self.assertEqual(self.report['outputs']['seq']['bytes'],747082)
        self.assertEqual(self.report['outputs']['bank']['bytes'],8008768)

    def test_only_two_boot_tables_changed(self):
        boot=self.inputs[0];changed=self.outputs['boot']
        allowed=set()
        for address in b.TABLES.values(): allowed.update(range(b.boot_offset(address),b.boot_offset(address)+47*8))
        self.assertTrue(all(i in allowed for i,(x,y) in enumerate(zip(boot,changed)) if x!=y))
        altered=list(self.inputs);altered[1]=altered[1]+b'X'
        with self.assertRaisesRegex(ValueError,'exact input identity'): b.build(*altered)


if __name__=='__main__': unittest.main()
