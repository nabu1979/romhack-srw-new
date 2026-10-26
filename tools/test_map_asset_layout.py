# SPDX-License-Identifier: MIT
"""Explicit asset-builder relocation guards, no original files required."""
import unittest
from map_asset_preflight import generate
class LayoutTests(unittest.TestCase):
    def test_compact_code_and_separate_owned_data(self):
        kwargs=dict(base=0x80208000,state=0x80218000,packed=0x80219000,decoded=0x8021e000,end=0x8022a000)
        blob,a=generate(**kwargs)
        self.assertEqual(blob,generate(**kwargs)[0]);self.assertEqual(a.base,kwargs['base'])
        self.assertLess(len(blob),0x8000)
        self.assertTrue(all(kwargs['base']<=address<kwargs['state'] for address in a.labels.values()))
    def test_bad_layout_rejected(self):
        for kwargs in ({'base':0x801ff000},{'state':0x80500000},{'state':0x80510ff0},
                       {'packed':0x80516000},{'decoded':0x80512000},{'end':0x80800004},
                       {'state':0x80510001},{'base':0x8050fff0},{'end':0x80517000}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):generate(**kwargs)
