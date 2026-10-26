# SPDX-License-Identifier: MIT
"""Synthetic live layout/native generated guard, not a captured battle frame."""
import unittest
from native_mips import words
from test_map_presentation_resource_guard import fixture as old_fixture,RET
import map_normal_presentation_guard as g
BASE=0x805B0000
# Original initializer-pinned roots; memory contents remain synthetic.
TERRAIN=g.TERRAIN_POINTERS
RAW,ASM=g.generate(BASE,TERRAIN)
def fixture(entry='admit'):
    m=old_fixture();m.code=words(RAW,BASE);m.pc=ASM.labels[entry];m.next_pc=m.pc+4
    for i,b in enumerate(RAW):m.put(BASE+i,b,1)
    for p,v in((0x801576CC,1),(0x801598C0,2),(0x800FECA0,0),(0x800FEB9C,0)):
        m.put(p,v)
    for i in range(96):
        p=g.EXPECTED_POINTERS[0]+i*256
        m.put(p,0x1234);m.put(p+0xF0,0);m.put(p+0xF4,0)
    for p,v in((0x801576E0,g.GRID),(0x801576E4,g.DESCRIPTORS),(0x801576EC,g.CLUT)):m.put(p,v)
    for i in range(6):m.put(0x801576F0+2*i,0x19+i,2)
    for i,v in g.clut_profile().items():m.put(g.CLUT+2*i,v,2)
    for i,p in enumerate(TERRAIN):
        m.put(0x8015851C+4*i,p)
        for j in range(22*17*3):m.put(p+j*16+3,3,1);m.put(p+j*16+7,0x7D,1)
    m.put(0x8015995C,0x1F,2);m.put(0x80159960,0x1E,2)
    for bank,p in enumerate(g.UNIT_POINTERS):
        m.put(0x80159B64+4*bank,p)
        for i in range(72):
            m.put(p+16*i+14,((489+i//16)<<6)|(i%16) if bank<2 else (499<<6)|2,2)
            m.put(p+16*i+3,3,1);m.put(p+16*i+7,0x7D,1)
    for p,v in((0x801576D7,0),(0x801576D8,0),(0x801576D9,63),(0x801576DA,63),(0x80101878,0),(0x80101880,0)):m.put(p,v,1)
    m.put(0x801576DE,0x0FFE,2)
    for i in range(4096):m.put(g.GRID+2*i,0,2)
    for i,v in enumerate((0x0011,0x5702,0xD702)):m.put(g.DESCRIPTORS+2*i,v,2)
    m.writes.clear();return m

def run(m):
    old=dict(m.memory);regs=list(m.r)
    for n in range(100000):
        if m.pc==RET:break
        m.step()
    else:raise AssertionError('guard budget')
    assert not m.writes and m.memory==old and not m.load_hazards
    assert all(m.r[i]==regs[i] for i in list(range(4,8))+list(range(16,24))+[28,29,30,31])
    return m.r[2],n

class NormalMapTests(unittest.TestCase):
    def test_admit_and_live_allow_native_terrain_units_not_zero_flags(self):
        for entry in('admit','shared_live'):
            m=fixture(entry);m.put(0x801598C0,0xFFFF0002)
            self.assertEqual(run(m)[0],1)
    def test_live_has_no_original_pool_or_opaque_source_requirement(self):
        m=fixture('shared_live');m.put(0x80116328,0x80585000);m.put(0x800851B0,0x80590000)
        m.r[4:8]=[11,22,33,44];self.assertEqual(run(m)[0],1)
        for p in(0x80116328,0x800851B0):
            m=fixture();m.put(p,0x80585000);self.assertEqual(run(m)[0],0)
    def test_every_old_task_primary_secondary_active_rejected(self):
        for i in(0,47,95):
            for off,value in((0,0x80000000),(0xF0,0x80118000),(0xF4,0x80118000)):
                m=fixture();m.put(g.EXPECTED_POINTERS[0]+i*256+off,value);self.assertEqual(run(m)[0],0)
    def test_optional_native_writers_reject_without_modifying_flags(self):
        for p,v in((0x801576CC,0),(0x801576CC,0x20000001),(0x801576CC,0x02000001),(0x801576CC,0x04000001),(0x801576CC,0x08000001),(0x800FECA0,8),(0x801598C0,0),(0x800FEB9C,1)):
            m=fixture();m.put(p,v);self.assertEqual(run(m)[0],0)
    def test_clut_and_tpage_alias_or_unit_packet_identity_reject(self):
        for p,v,w in((g.CLUT,480<<6,2),(0x801576F0,5,2),(0x8015995C,5,2),(0x80159B64,g.UNIT_POINTERS[1],4),(g.UNIT_POINTERS[3]+71*16+14,480<<6,2),(0x8015851C,TERRAIN[0]+4,4)):
            m=fixture();m.put(p,v,w);self.assertEqual(run(m)[0],0)
        m=fixture();m.put(g.UNIT_POINTERS[0]+7,0x7F,1);self.assertEqual(run(m)[0],1)
    def test_actual_view_descriptors_and_border_exclude_holes(self):
        for value in(0x6001,0x7001,0x8801,0xD801,0xF001):
            m=fixture();m.put(g.DESCRIPTORS+4,value,2);self.assertEqual(run(m)[0],0)
        m=fixture();m.put(0x801576DE,0xF000,2);self.assertEqual(run(m)[0],0)
        # Uninitialized CLUT hole is never read or required to be zero.
        m=fixture();m.put(g.CLUT+96*2,0xDEAD,2);self.assertEqual(run(m)[0],1)
    def test_last_view_cell_and_terrain_packet_boundary_are_checked(self):
        m=fixture();m.put(g.GRID+2*(15*64+20),1,2)
        for off in(0,2,4):m.put(g.DESCRIPTORS+6+off,0x6000 if off==4 else 0,2)
        self.assertEqual(run(m)[0],0)
        for p in (TERRAIN[0]+(22*17*3-1)*16+7,TERRAIN[1]+3):
            m=fixture();m.put(p,0,1);self.assertEqual(run(m)[0],0)
    def test_relocation_and_readonly_table_bounds(self):
        newbase=0x80610000;raw,a=g.generate(newbase)
        self.assertEqual(a.labels['code_end']-a.labels['clut_expected_table'],1152)
        m=fixture();m.code=words(raw,newbase)
        for i,b in enumerate(raw):m.put(newbase+i,b,1)
        m.pc=a.labels['shared_live'];m.next_pc=m.pc+4;m.writes.clear()
        self.assertEqual(run(m)[0],1)
        with self.assertRaises(ValueError):g.generate(newbase,(TERRAIN[0]+4,TERRAIN[1]))
    def test_flip_bank_scroll_edges_and_referenced_span_bounds(self):
        for scroll in(0,1,63):
            m=fixture();m.put(0x80101878,scroll,1);m.put(0x80101880,scroll,1)
            m.put(g.GRID+2*(scroll*64+scroll),0x8000,2);self.assertEqual(run(m)[0],1)
        for p,v,w in((0x80101878,255,1),(0x801576D9,64,1),(g.GRID,0x7FFF,2),(0x801576E4,g.DESCRIPTORS+4,4)):
            m=fixture();m.put(p,v,w);self.assertEqual(run(m)[0],0)

if __name__=='__main__':unittest.main()
