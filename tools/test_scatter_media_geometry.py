# SPDX-License-Identifier: MIT
"""Pure geometry/root/sector models only; no media generation or disc reads."""
import copy
import unittest
from unittest.mock import patch
import new_media as m
import resident_scatter_contract as s
from test_new_media import root

class ScatterMediaGeometryTests(unittest.TestCase):
    def image(self,extension_bytes):
        core=bytes(65536);extra=bytes([19])*extension_bytes
        return core+extra,s.build(core,extra,metadata_bytes=256,payload_bytes=18*2048)
    def test_legacy_exact_geometry_and_markers(self):
        e,end=m.new_extent_layout(bytes(65536))
        self.assertEqual(e,{'NEWBOOT.EXE':(m.FREE_BEGIN,38912),'NEWCORE.BIN':(m.FREE_BEGIN+19,65536)})
        self.assertEqual(end,m.FREE_BEGIN+51)
        for lba in range(m.FREE_BEGIN,end):
            self.assertEqual(m.new_extent_submode(lba,end),0x89 if lba in(m.FREE_BEGIN+18,end-1) else 8)
    def test_extension_sizes_root_and_eof(self):
        for n in (4,2048,8192,16384):
            with self.subTest(n=n):
                image,manifest=self.image(n);e,end=m.new_extent_layout(image,scatter_manifest=manifest)
                self.assertEqual(end,m.FREE_BEGIN+19+(len(image)+2047)//2048)
                self.assertEqual(e['NEWCORE.BIN'][1],len(image))
                after,_=m.root_edit(root(),e,40)
                entries={r['id']:r for b,r in m.records(after)}
                self.assertEqual(entries[b'NEWCORE.BIN;1']['size'],len(image))
                self.assertEqual(entries[b'NEWCORE.BIN;1']['lba'],m.FREE_BEGIN+19)
                markers=[l for l in range(m.FREE_BEGIN,end)if m.new_extent_submode(l,end)==0x89]
                self.assertEqual(markers,[m.FREE_BEGIN+18,end-1])
                old={r['id']:b for b,r in m.records(root())}
                new={r['id']:b for b,r in m.records(after)}
                self.assertEqual(old[b'ORIGINAL.BIN;1'],new[b'ORIGINAL.BIN;1'])
    def test_reject_missing_manifest_mismatch_and_bounds(self):
        image,manifest=self.image(8192)
        with self.assertRaises(ValueError):m.new_extent_layout(image)
        with self.assertRaises(ValueError):m.new_extent_layout(image,38916,manifest)
        with self.assertRaises(ValueError):m.new_extent_layout(image[:-4],scatter_manifest=manifest)
        corrupt=bytes([1])+image[1:]
        with self.assertRaises(ValueError):m.new_extent_layout(corrupt,scatter_manifest=manifest)
        wrong=copy.deepcopy(manifest);wrong['code_extents'][1]['destination']=0x80210000
        with self.assertRaises(ValueError):m.new_extent_layout(image,scatter_manifest=wrong)
        with patch.object(m,'FREE_END',m.FREE_BEGIN+52):
            with self.assertRaises(ValueError):m.new_extent_layout(image,scatter_manifest=manifest)
        end=m.FREE_BEGIN+55
        for lba in(m.FREE_BEGIN-1,end):
            with self.assertRaises(ValueError):m.new_extent_submode(lba,end)
    def test_submode_sector_edc_ecc_roundtrip(self):
        image,manifest=self.image(8192);_,end=m.new_extent_layout(image,scatter_manifest=manifest)
        for lba in(m.FREE_BEGIN,m.FREE_BEGIN+18,m.FREE_BEGIN+19,end-1):
            raw=bytearray(m.RAW);raw[:12]=m.xa.SYNC;raw[12:15]=m.xa.address(lba);raw[15]=2
            mode=m.new_extent_submode(lba,end);raw[16:24]=bytes((0,0,mode,0))*2
            payload=bytes([lba&255])*2048;raw[24:2072]=payload
            self.assertEqual(m.xa.validate_sector(m.xa.regenerated(raw),lba),payload)

if __name__=='__main__':unittest.main()
