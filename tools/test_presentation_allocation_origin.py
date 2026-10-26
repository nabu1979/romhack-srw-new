# SPDX-License-Identifier: MIT
"""Original initializer pointer formulas and transient texture retirement.
No GPU/BIOS execution, no runtime93 observation or generalized allocator proof.
"""
import unittest
from test_combat_commit_native import BOOT,MAP,run_commit,RETURN

def machine():return run_commit(BOOT.read_bytes(),MAP.read_bytes(),[(0x40000,230,0,7,1)],initialize_only=True)[0]
def until(m,start,stop):
    m.pc=start;m.next_pc=start+4
    for _ in range(2000):
        if m.pc==stop:break
        m.step()
    else:raise AssertionError('bounded origin test')
    assert not m.load_hazards

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class AllocationOriginTests(unittest.TestCase):
    def test_palette_origin_and_two_explicit_memset_arguments(self):
        m=machine();root=m.get(0x80030A68);self.assertEqual(root,0x80061504)
        until(m,0x800B7E9C,0x800DC874)
        self.assertEqual(m.r[4:6],[root,root+0x4000])
        until(m,m.pc,0x80056B64)
        self.assertEqual(m.r[4:7],[root,0,0x4000])
        self.assertEqual(m.get(0x800FEBA8),root);self.assertEqual(m.get(0x80100E38),root+0x4000)
        # Explicit BIOSmemset omission: capture arguments, not actual BIOS.
        m.code[0x80056B64]=0x03E00008;m.code[0x80056B68]=0
        m.step();m.step()
        until(m,m.pc,0x80056B64)
        self.assertEqual(m.r[4:7],[root+0x4000,0,0x4000])
    def test_map_init_pool_origin_is_root_plus8000_not256aligned(self):
        m=machine();root=m.get(0x80030A68)
        until(m,0x8014CCD8,0x80037D64)
        self.assertEqual(m.get(0x80116328),root+0x8000)
        self.assertEqual((root+0x8000)&255,4)
        self.assertEqual(root+0x8000+0x6000,root+0xE000)
    def test_upload_tail_can_clear_texture_source_without_freeing_vram(self):
        for clear in(0,0x80):
            m=machine();m.r[16]=0;m.r[17]=clear;m.put(0x800851B0,0x801B0000)
            until(m,0x80037D38,0x80037D4C)
            self.assertEqual(m.get(0x800851B0),0 if clear else 0x801B0000)
            # Starts AFTER originalLoadImage; no GPUcompletion inferred.
    def test_graphics_descriptor_retirement_is_separate(self):
        m=machine();m.r[17]=48;m.put(0x80101CAC+48,0x801B0000)
        until(m,0x800EE298,0x800EE2B8)
        self.assertEqual(m.get(0x80101CAC+48),0)
        self.assertEqual(m.get(0x801160F4),0x801B0000)

if __name__=='__main__':unittest.main()
