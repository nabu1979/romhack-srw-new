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
    m.put(0x80122ACC,0);m.put(0x80122AD0,0)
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
    def test_callback5_exact_active_profile_or_all_inactive(self):
        def profile():
            m=fixture();m.put(0x80115EC0,0x800DAB20)
            for i in range(4):m.put(0x800F83E4+i*0x11E4,0)
            for p,v in ((0x800F83E4,0x008B0005),(0x800F83E8,0x79C0008F),(0x800F83EC,0x0000010B)):
                m.put(p,v)
            for p,v in ((0x800F95C0,16),(0x800F95C2,16),(0x800612A4,1024),(0x800612A6,512)):m.put(p,v,2)
            return m
        self.assertEqual(run(profile())[0],1)
        m=profile();m.put(0x800F83E4,0);self.assertEqual(run(m)[0],1)
        for p,v in [(0x800F83E8,0x7800008F),(0x800F83E4,0x00050005),
                    (0x800F83EC,0x0000010C),(0x800F83E4+0x11E4,1),
                    (0x800F95C0,0),(0x800612A4,512)]:
            m=profile();m.put(p,v);self.assertEqual(run(m)[0],0)

    def test_known_inactive_window_and_native_palette_callback_absence(self):
        m=fixture();m.put(0x80115ECC,0x800BC05C);m.put(0x80103548,0x8006F504)
        slots=[0x8006F504+b*0x588+w*0x48+0x4F4 for b in range(2)for w in range(2)]
        for p in slots:m.put(p,0x00FF7A00)
        m.put(0x80115ED4,0);m.put(0x801576CC,0x40000001)
        self.assertEqual(run(m)[0],1)
        for p in slots:
            n=fixture();n.memory.update(m.memory);n.put(p,1<<27)
            self.assertEqual(run(n)[0],0)
        n=fixture();n.put(0x80115ED4,0)
        self.assertEqual(run(n)[0],0) # no unproved mode0/10-absent acceptance

    def test_exact_animation_profile_and_changed_descriptor_reject(self):
        def profile():
            m=fixture();m.put(0x801576CC,0x4C000191)
            m.put(0x80122ACC,0x80123454);m.put(0x80122AD0,0x801234E1)
            for p,vs in [(0x80159BC8,(0,255)),(0x80159860,(1,5,255)),
                         (0x801598B0,(0,1,2,3,255,255)),
                         (0x80123454,(1,140,1,5,15,1,139)),
                         (0x801234E6,(1,16,5,16,2)),(0x801234FA,(2,29,5,16,10))]:
                for i,v in enumerate(vs):m.put(p+i,v,1)
            m.put(0x8015CF4C,74,1);m.put(0x80159B95,79,1);m.put(0x80159B99,79,1)
            return m
        self.assertEqual(run(profile())[0],1)
        for p,v in [(0x80159BC9,0),(0x80159862,1),(0x801598B0,5),
                    (0x80123458,0),(0x801234E8,0),(0x801234FE,0),
                    (0x8015CF4C,75),(0x80159B95,80),(0x80159B99,80)]:
            m=profile();m.put(p,v,1);self.assertEqual(run(m)[0],0)

    def test_signed_scroll_matches_native_lb_and_border_bounds(self):
        for x,y in ((22,254),(255,255),(128,128),(127,127),(0,0),(63,63)):
            m=fixture();m.put(0x80101878,x,1);m.put(0x80101880,y,1)
            self.assertEqual(run(m)[0],1)

    def test_flip_bank_scroll_edges_and_referenced_span_bounds(self):
        for scroll in(0,1,63):
            m=fixture();m.put(0x80101878,scroll,1);m.put(0x80101880,scroll,1)
            m.put(g.GRID+2*(scroll*64+scroll),0x8000,2);self.assertEqual(run(m)[0],1)
        for p,v,w in((0x801576D9,64,1),(g.GRID,0x7FFF,2),(0x801576E4,g.DESCRIPTORS+4,4)):
            m=fixture();m.put(p,v,w);self.assertEqual(run(m)[0],0)

if __name__=='__main__':unittest.main()
