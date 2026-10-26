# SPDX-License-Identifier: MIT
"""Restricted native callback palette paths; not all-MAP callback certification."""
import unittest
from test_combat_commit_native import BOOT,MAP,run_commit,RETURN
SOURCE,DEST=0x80230000,0x80234000

def machine():
    m,_=run_commit(BOOT.read_bytes(),MAP.read_bytes(),[(0x40000,230,0,7,1)],initialize_only=True)
    m.put(0x80100E38,SOURCE);m.put(0x800FEBA8,DEST)
    for i in range(0x4000):m.put(SOURCE+i,(i*7)&255,1);m.put(DEST+i,0xA5,1)
    for p in(0x800FDF7C,0x800FE004,0x800FE008,0x801576CC,0x801576D0,0x801598C0,0x800FE2D0):m.put(p,0)
    return m

def run(m,entry):
    m.pc=entry;m.next_pc=entry+4;m.r[31]=RETURN;first=len(m.writes)
    for _ in range(500000):
        if m.pc==RETURN:break
        m.step()
    else:raise AssertionError('budget')
    assert not m.load_hazards
    return m.writes[first:]

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class CallbackPaletteTests(unittest.TestCase):
    def test_slot0_restricted_four_modes_write_only_output_and_stack(self):
        for mode in range(4):
            m=machine();m.put(0x801576CC,mode<<30)
            writes=run(m,0x80124A84)
            self.assertTrue(all(DEST<=p and p+n<=DEST+0x4000 or 0x801FEFD8<=p and p+n<=0x801FF000 for p,n,v in writes))
            self.assertNotIn(0x80124F64,m.executed);self.assertNotIn(0x801259A4,m.executed)
            self.assertNotIn(0x80125CD4,m.executed);self.assertNotIn(0x80050E00,m.executed)
    def test_slot10_native_fixed_palette_regions_only(self):
        m=machine();writes=run(m,0x800EAB14)
        output={p for p,n,v in writes if DEST<=p<DEST+0x4000}
        self.assertEqual(output,set(range(DEST,DEST+0x2000,2))|set(range(DEST+0x3E00,DEST+0x4000,2)))
        self.assertTrue(all(p in output or 0x801FEFE8<=p and p+n<=0x801FF000 for p,n,v in writes))
    def test_slot0_then10_rebuild_after_borrowed_source512_restore(self):
        for mode in range(4):
            m=machine();m.put(0x801576CC,mode<<30)
            # Nonzero interpolation exercises actual multiply/shift blending.
            for control in(0x800FDF7C,0x800FE004,0x800FE008):m.put(control,128|(0x3D5A<<16))
            original=bytes(m.get(SOURCE+i,1)for i in range(0x4000))
            run(m,0x80124A84);run(m,0x800EAB14)
            expected=bytes(m.get(DEST+i,1)for i in range(0x4000))
            for i in range(512):m.put(SOURCE+i,0x12,1)
            run(m,0x80124A84);run(m,0x800EAB14)
            for i in range(512):m.put(SOURCE+i,original[i],1)
            run(m,0x80124A84);run(m,0x800EAB14)
            self.assertEqual(bytes(m.get(SOURCE+i,1)for i in range(0x4000)),original)
            self.assertEqual(bytes(m.get(DEST+i,1)for i in range(0x4000)),expected)
            # CPU palette equivalence only, not GPU CLUT restore/completion.

    def test_unregister_all_exactly16_words(self):
        m=machine();m.r[4]=0xFFFFFFFF;writes=run(m,0x8003277C)
        self.assertEqual(writes,[(0x80115EAC+i*4,4,0)for i in range(15,-1,-1)])

if __name__=='__main__':unittest.main()
