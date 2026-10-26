# SPDX-License-Identifier: MIT
"""Native VRAM environment argument/layout checks, no GPU execution."""
import unittest
from test_combat_commit_native import BOOT,MAP,run_commit,RETURN

def machine():return run_commit(BOOT.read_bytes(),MAP.read_bytes(),[(0x40000,230,0,7,1)],initialize_only=True)[0]
def run(m,start,stop):
    m.pc=start;m.next_pc=start+4
    for _ in range(3000):
        if m.pc==stop:return
        m.step()
    raise AssertionError('bounded layout test')
def rect(m,p):return tuple(m.get(p+i*2,2)for i in range(4))
def overlaps(a,b):return a[0]<b[0]+b[2] and b[0]<a[0]+a[2] and a[1]<b[1]+b[3] and b[1]<a[1]+a[3]

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class DisplayRectTests(unittest.TestCase):
    def test_native_default_env_field_layout(self):
        for entry in(0x80050634,0x80050704):
            for y in(0,240):
                m=machine();p=0x80190000;m.r[4:8]=[p,0,y,320];m.put(m.r[29]+16,240)
                m.put(0x8005B88C,0);m.put(0x800612A0,0,1)
                run(m,entry,RETURN)
                self.assertEqual(rect(m,p),(0,y,320,240))
                self.assertEqual(m.r[2],p);self.assertFalse(m.load_hazards)
    def test_frame_swap_selects_actual_pair_by_index(self):
        for index in(0,1):
            m=machine();m.put(0x800FE334,index)
            run(m,0x80031E40,0x800526D8)
            self.assertEqual(m.r[4],0x80115E84+index*20)
            # Explicit service stub: no PutDispEnv/GPU/cache update executed.
            m.code[0x800526D8]=0x03E00008;m.code[0x800526DC]=0
            run(m,m.pc,0x80052500)
            self.assertEqual(m.r[4],0x80115DCC+(index^1)*92)
            self.assertFalse(m.load_hazards)
    def test_native_common_palette_upload_rect_and_geometric_nonoverlap(self):
        m=machine();m.put(0x800FEBA8,0x80190000)
        run(m,0x80031EFC,0x80052150)
        self.assertEqual(rect(m,m.r[4]),(0,480,256,32));self.assertEqual(m.r[5],0x80190000)
        texture=(322,8,60,240)
        for occupied in[(0,0,320,240),(0,240,320,240),(0,480,256,32)]:self.assertFalse(overlaps(texture,occupied))
        self.assertTrue(overlaps(texture,(0,0,384,240))) # unsupported wider mode
        self.assertTrue(overlaps(texture,(322,8,16,1))) # arbitrary other CLUT cannot be assumed safe
        self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
