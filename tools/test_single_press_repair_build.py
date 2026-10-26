# SPDX-License-Identifier: MIT
"""Single-press v002 repair integrator tests; fixtures and generated game-derived files stay local.

No binary fixtures are embedded. Temporary private artifacts are removed by the
standard-library TemporaryDirectory context; source BOOT/MAP are never edited.
"""
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from build_single_press_repair import build, MAP_SHA
from resident_loader import ORIGINAL_SHA, MEM8_SHA, sha, STAGING, BASE
from skip_single_press_v2 import generate, HOOKS, STATE, STATE_END, PLAYER_HOOK

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'


class RejectionTests(unittest.TestCase):
    def test_wrong_original_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            private=Path(tmp)/'private';private.mkdir()
            original=private/'BOOT';original.write_bytes(b'not original')
            output=private/'output'
            with self.assertRaisesRegex(ValueError,'original BOOT hash'):
                build(original,private/'absent-map',output)
            self.assertFalse(output.exists())
            self.assertEqual(original.read_bytes(),b'not original')


@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private verified sources unavailable')
class IntegratorTests(unittest.TestCase):
    def test_wrong_map_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            private=Path(tmp)/'private';private.mkdir()
            mp=private/'MAP';mp.write_bytes(b'wrong map')
            output=private/'output'
            before=sha(BOOT.read_bytes())
            with self.assertRaisesRegex(ValueError,'reviewed MAP hash'):
                build(BOOT,mp,output)
            self.assertFalse(output.exists())
            self.assertEqual(sha(BOOT.read_bytes()),before)
            self.assertEqual(mp.read_bytes(),b'wrong map')

    def test_deterministic_artifacts_contract_and_source_preservation(self):
        original=BOOT.read_bytes();mp=MAP.read_bytes()
        self.assertEqual(sha(original),ORIGINAL_SHA)
        self.assertEqual(sha(mp),MAP_SHA)
        with tempfile.TemporaryDirectory() as tmp:
            private=Path(tmp)/'private'
            first,second=private/'first',private/'second'
            r=build(BOOT,MAP,first);r2=build(BOOT,MAP,second)
            self.assertEqual(r,r2)
            self.assertEqual(r['mode'],'single_press_v2')
            self.assertIs(r['runtime_verified'],False)
            self.assertEqual(set(p.name for p in first.iterdir()),
                             {'NEWBOOT.EXE','NEWCORE.BIN','SLPS_005.50','BUILD.json'})
            self.assertEqual(json.loads((first/'BUILD.json').read_text()),json.loads(json.dumps(r)))
            for name,meta in r['artifacts'].items():
                b=(first/name).read_bytes()
                self.assertEqual(b,(second/name).read_bytes())
                self.assertEqual(meta,{'bytes':len(b),'sha256':sha(b)})
            target=(first/'SLPS_005.50').read_bytes()
            self.assertEqual(sha(target),MEM8_SHA)
            self.assertEqual([i for i,(a,b) in enumerate(zip(original,target))if a!=b],[0x22F0])
            self.assertEqual((original[0x22F0],target[0x22F0]),(2,8))
            raw,asm=generate();core=(first/'NEWCORE.BIN').read_bytes()
            self.assertEqual(core,raw.ljust(65536,b'\0'))
            self.assertEqual(r['raw_core_bytes'],len(raw))
            c=r['loader_contract']
            self.assertEqual(c['init_entry'],asm.labels['init'])
            self.assertEqual(c['metadata_ranges'],[(STATE,STATE_END)])
            self.assertEqual(c['aux_crc'],zlib.crc32(core))
            self.assertEqual(c['aux_sha256'],sha(core))
            self.assertEqual(c['aux_size'],65536)
            self.assertEqual(len(c['patches']),13)
            self.assertNotIn('data_ranges',c)
            self.assertNotIn('data',c['ownership'])
            self.assertNotIn('cache',asm.labels)
            self.assertEqual(r['metadata_range'],[STATE,STATE_END])
            self.assertIn('No read/decode cache implemented in this trial.',r['limits'])
            expected=[]
            for name,(address,preimage) in HOOKS.items():
                self.assertEqual(struct.unpack_from('<II',original,2048+address-0x80030000),preimage)
                expected.extend([(address,preimage[0],(2<<26)|((asm.labels[name]>>2)&0x3FFFFFF)),
                                 (address+4,preimage[1],0)])
            address,preimage=PLAYER_HOOK
            self.assertEqual(struct.unpack_from('<I',original,2048+address-0x80030000)[0],preimage)
            expected.append((address,preimage,asm.labels['player']))
            self.assertEqual(c['patches'],expected)
            self.assertNotIn(0x800BE858,[p[0] for p in c['patches']])
            wrapper=(first/'NEWBOOT.EXE').read_bytes()
            self.assertEqual(wrapper[:8],b'PS-X EXE')
            self.assertEqual(struct.unpack_from('<I',wrapper,0x10)[0],BASE)
            self.assertEqual(struct.unpack_from('<I',wrapper,0x18)[0],STAGING)
            self.assertIn(b'cdrom:\\NEWCORE.BIN;1\0',wrapper)
            self.assertIn(b'cdrom:\\SLPS_005.50;1\0',wrapper)
        self.assertEqual(BOOT.read_bytes(),original)
        self.assertEqual(MAP.read_bytes(),mp)

    def test_no_overwrite_and_no_public_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            private=Path(tmp)/'private';private.mkdir()
            output=private/'existing';output.mkdir()
            marker=output/'keep';marker.write_bytes(b'preserve')
            for path in (output,private,Path(tmp)/'public'):
                with self.assertRaisesRegex(ValueError,'new private output'):
                    build(BOOT,MAP,path)
            self.assertEqual(list(output.iterdir()),[marker])
            self.assertEqual(marker.read_bytes(),b'preserve')
            self.assertFalse((Path(tmp)/'public').exists())

if __name__=='__main__':unittest.main()
