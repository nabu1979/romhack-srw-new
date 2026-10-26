# SPDX-License-Identifier: MIT
"""Synthetic guard fixture, NOT captured ordinary93 state or allocation proof."""
import unittest
from native_mips import Machine,words
import map_presentation_resource_guard as g
BASE,RET=0x805B0000,0x81234560
PTRS=(*g.EXPECTED_POINTERS,0)

def fixture():
    raw,a=g.generate(BASE);m=Machine(words(raw,BASE),BASE)
    m.r[4:8]=PTRS;m.r[31]=RET
    m.put(g.ROOT_FIELD,g.NATIVE_ROOT);m.put(g.TEXTURE_SOURCE_FIELD,PTRS[3])
    for i in range(16):m.put(0x80115EAC+4*i,g.CALLBACKS.get(i,0))
    for p in(0x801576CC,0x801598C0,0x801576D0,0x800FE2D0,0x800FE334,0x8005B88C):m.put(p,0)
    for i,y in enumerate((0,240)):
        for p in(0x80115DCC+92*i,0x80115E84+20*i):
            m.put(p,y<<16);m.put(p+4,(240<<16)|320)
        m.put(0x80115DCC+92*i+8,y<<16)
        for off in(16,17,18):m.put(0x80115E84+20*i+off,0,1)
    for p in(0x800612B0,0x8006130C):m.put(p,0);m.put(p+4,(240<<16)|320)
    for off in(16,17,18):m.put(0x8006130C+off,0,1)
    m.put(0x800612A0,0,1);m.put(0x800851AC,0xB)
    m.put(0x80079BC4,(8<<16)|322);m.put(0x80079BC8,(240<<16)|60)
    for (p,reg,n,align),value in zip(g.POINTERS,PTRS):m.put(p,value)
    m.put(0x80116178,PTRS[1])
    return m

def execute(m):
    before=dict(m.memory);regs=list(m.r)
    for _ in range(10000):
        if m.pc==RET:break
        m.step()
    else:raise AssertionError('guard budget')
    assert not m.writes and m.memory==before and not m.load_hazards
    assert all(m.r[i]==regs[i]for i in list(range(4,8))+list(range(16,24))+[28,29,30,31])
    return m.r[2]

class ResourceGuardTests(unittest.TestCase):
    def test_known_synthetic_layout_passes_both_cache_rects_and_index(self):
        for index in(0,1):
            m=fixture();m.put(0x800FE334,index)
            m.put(0x800612B0,(index^1)*240<<16);m.put(0x8006130C,index*240<<16)
            self.assertEqual(execute(m),1)
    def test_pinned_native_root_and_opaque_texture_zero_or_nonzero(self):
        for opaque in(0,0x801B0000,0xFFFFFFFF):
            m=fixture();m.r[7]=opaque;m.put(g.TEXTURE_SOURCE_FIELD,opaque)
            self.assertEqual(execute(m),1) # not dereferenced or claimedlive
        m=fixture();m.put(g.ROOT_FIELD,g.NATIVE_ROOT+4);self.assertEqual(execute(m),0)
        m=fixture();m.put(g.TEXTURE_SOURCE_FIELD,4);self.assertEqual(execute(m),0)

    def test_every_callback_slot_unknown_or_missing_rejected(self):
        for index in range(16):
            m=fixture();m.put(0x80115EAC+4*index,0x80030000)
            self.assertEqual(execute(m),0)
    def test_palette_modes_video_rectangle_and_owner_mismatch_reject(self):
        for p,v,width in[(0x801576CC,1,4),(0x801598C0,0x10,4),(0x801576D0,1,4),
                (0x800FE2D0,2,4),(0x800FE2D0,0x10,4),(0x800FE334,2,4),
                (0x8005B88C,1,4),(0x800612A0,1,1),(0x80115E95,1,1),
                (0x8006131D,1,1),(0x80115DD0,(240<<16)|384,4),
                (0x80115E28,322,4),(0x800612B0,322,4),(0x800851AC,0xB|0x40,4),
                (0x80079BC4,(8<<16)|320,4),(0x80116178,PTRS[1]+4,4)]:
            m=fixture();m.put(p,v,width);self.assertEqual(execute(m),0,hex(p))
    def test_pointers_full_bounds_alias_and_identity_rejected(self):
        for idx,addr in[(0,0x801FA100),(1,0x801FC004),(2,PTRS[1]),
                         (0,0x801E6000),(1,0x80040000),(2,0x80118000),(0,PTRS[0]+4)]:
            m=fixture();m.r[4+idx]=addr;m.put(g.POINTERS[idx][0],addr)
            if idx==1:m.put(0x80116178,addr)
            self.assertEqual(execute(m),0,(idx,hex(addr)))
        m=fixture();m.put(0x800FEBA8,PTRS[2]+4);self.assertEqual(execute(m),0)

class RenderKindSourceTests(unittest.TestCase):
    def test_native_setup_ops_preserve_zero_type_but_do_not_fix_type7(self):
        from test_combat_commit_native import BOOT,MAP,run_commit
        if not(BOOT.is_file()and MAP.is_file()):self.skipTest('private originals unavailable')
        for seed in(0,7):
            m,_=run_commit(BOOT.read_bytes(),MAP.read_bytes(),[(0x40000,230,0,7,1)],initialize_only=True)
            slot,script=0x80260000,0x80270000
            for off in range(256):m.put(slot+off,0,1)
            m.put(slot,seed<<13);m.put(script,0,1);m.put(script+1,0,1)
            for i in range(3):m.put(0x80080DB0+i,0,1)
            m.put(0x800851AC,0x0B)
            self.assertEqual(m.get(0x80030A1C+7*4),0x80038DC8)
            for entry,operand in[(0x800EE5EC,0),(0x800EFC5C,0),(0x800EFD6C,0x33),(0x800EFBE0,0)]:
                m.r[4:7]=[slot,script,operand];m.r[31]=RET;m.pc=entry;m.next_pc=entry+4
                for _ in range(1000):
                    if m.pc==RET:break
                    m.step()
                else:self.fail('native graphics setup budget')
                self.assertEqual((m.get(slot)>>13)&7,seed)
            self.assertFalse(m.load_hazards)
        # Zeroed owned slot remains type0; a preexisting type7 is NOT repaired.
        # Other owned opcodes and child-copy lifecycle require their own proof.

if __name__=='__main__':unittest.main()
