# SPDX-License-Identifier: MIT
"""Asset/native-copy tests only. No claim of actual GPU or gameplay timing."""
import hashlib
import os
from pathlib import Path
import struct
import unittest
import lzb
import f_style_assets as f
import f_style_asset_init as init
from native_mips import Machine,words
from private_test_inputs import read_original_asset

def originals():
    packed=read_original_asset('MAP/ANIME.DAT')
    return {i:lzb.decode(packed[s:e]).data for i,s,e in
            ((0,4,15438),(1,15442,16032),(2,16036,16904),(3,16908,17538),(7,18405,18691))}

class PureTests(unittest.TestCase):
    def test_reject_unknown_source(self):
        with self.assertRaisesRegex(ValueError,'identity'):f.extract(bytes(200))

    def test_miss_shadow_bounds(self):
        p=f.miss_pixels()
        self.assertEqual((len(p),len(p[0])),(16,16))
        self.assertEqual(p[0][0],2)
        self.assertEqual(p[5][15],1)
        self.assertTrue(all(x==0 for row in p[6:] for x in row))

class PrivateAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=os.environ.get('F_STYLE_EFFECT')
        if not path:raise unittest.SkipTest('F_STYLE_EFFECT private original input required')
        cls.effect=Path(path).read_bytes();cls.assets=f.extract(cls.effect)
        cls.before=originals();cls.after=f.build_owned_copies(cls.before,cls.assets)
        cls.addresses={0:0x80590000,1:0x80598000,2:0x80599000,3:0x8059b000,7:0x8059c000}
        cls.blob,cls.asm=init.generate(0x80264000,cls.addresses,cls.assets)

    def test_exact_metadata_receipt(self):
        self.assertEqual(f.sha(self.assets.metadata),f.META_SHA)
        self.assertEqual(self.assets.sprites[184].pixels[6][3],2)
        self.assertEqual(self.assets.sprites[184].pixels[7][3],1)

    def test_pixels_palettes_anchors(self):
        for n,(frame,index)in enumerate(sorted(f.FRAME_SPRITES.items())):
            s=self.assets.sprites[index];tid=192+n
            grid=struct.unpack_from('<4B2h',self.after[3],frame*8)
            self.assertEqual(grid,(n,60,n+1,61,s.anchor_x,s.anchor_y))
            cell=struct.unpack_from('<H',self.after[2],60*128+n*2)[0]
            self.assertEqual(cell&255,tid)
            pal=(cell>>8)&15
            for y in range(16):
                for x in range(16):
                    b=self.after[0][((tid//15)*16+y)*120+((tid%15)*16+x)//2]
                    pixel=(b>>(4*(x&1)))&15
                    expected=s.pixels[y][x] if y<s.height and x<s.width else 0
                    self.assertEqual(pixel,expected)
            if frame<=64:
                self.assertEqual(self.after[1][pal*32:pal*32+32],struct.pack('<16H',*self.assets.palettes[13]))
            else:
                self.assertEqual(self.after[1][pal*32:pal*32+32],struct.pack('<16H',*self.assets.palettes[s.palette]))

    def test_all_twentyfive_gauge_levels(self):
        fill=self.assets.palettes[13][7];empty=self.assets.palettes[16][12]
        for level in range(25):
            result=[]
            for segment in range(3):
                n=max(0,min(8,level-segment*8))
                off=(f.MASK_COLOR_INDEX+n*16)*2
                result.extend(struct.unpack_from('<8H',self.after[7],off))
            self.assertEqual(result,[fill]*level+[empty]*(24-level))

    def test_native_unflipped_frame_anchor(self):
        boot=Path(__file__).resolve().parents[1]/'private/inputs/main/identity/BOOT.bin'
        raw=boot.read_bytes()
        self.assertEqual(f.sha(raw),'72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50')
        code=words(raw[2048:],0x80030000)
        for frame in (*f.FRAME_SPRITES,127):
            data=self.after[3][frame*8:frame*8+8]
            ax,ay=struct.unpack_from('<2h',data,4)
            regs=[0]*32;regs[2]=0x80250000;regs[17]=0x80251000;regs[18]=0x80252000
            m=Machine(code,0x800391a8,regs)
            m.memory.update({regs[2]+i:v for i,v in enumerate(data)});m.put(regs[17],0)
            for _ in range(200):
                if m.pc==0x800393f4:break
                m.step()
            else:self.fail('native frame geometry instruction bound')
            def signed(v):return v if v<0x80000000 else v-0x100000000
            xy=[(signed(m.get(regs[18]+n)),signed(m.get(regs[18]+n+4)))for n in (0,16,32,48)]
            self.assertEqual(xy,[(-ax*256,-ay*256),((16-ax)*256,-ay*256),(-ax*256,(16-ay)*256),((16-ax)*256,(16-ay)*256)])
            self.assertFalse(m.load_hazards)

    def test_f_native_digit_clut_is_not_controller_row(self):
        path=os.environ.get('F_STYLE_EXE')
        if not path:raise unittest.SkipTest('F_STYLE_EXE private original input required')
        raw=Path(path).read_bytes()
        self.assertEqual(f.sha(raw),'8b02aae34321c7f4286d9ad9ca995d7ccddec49e6b4c842b8da56c5655d10d9d')
        code=words(raw[2048:],0x80010000)
        regs=[0]*32;regs[4]=0x80250000;regs[5]=0xc051;regs[31]=0x80000000
        m=Machine(code,0x8005e0c8,regs)
        m.put(regs[4],0);m.put(0x80146e48,0)
        m.memory.update({0x801273c8+i:v for i,v in enumerate(raw[2048+0x1173c8:2048+0x1173d8])})
        for _ in range(150):
            if m.pc==regs[31]:break
            m.step()
        else:self.fail('F task flags native bound')
        self.assertEqual(m.get(regs[4])>>23,0x100)
        r=[0]*32;r[14]=regs[4];r[2]=0x80251000;r[29]=0x80252000
        draw=Machine(code,0x8005bc74,r);draw.memory.update(m.memory)
        draw.put(r[2]+2,13,2)
        for _ in range(5):draw.step()
        self.assertEqual(draw.get(r[29]+0x68,2),0x10d)
        self.assertFalse(draw.load_hazards)
        for i in range(181,193):
            self.assertLessEqual({p for row in self.assets.sprites[i].pixels for p in row},{0,1,2})
        self.assertEqual(self.after[1][10*32:11*32],struct.pack('<16H',*self.assets.palettes[13]))
        self.assertEqual(self.after[1][11*32:12*32],struct.pack('<16H',*self.assets.palettes[16]))

    def test_only_declared_bytes_and_no_input_mutation(self):
        allowed={i:set()for i in f.SIZES}
        for i,o,d in f.patches(self.assets):allowed[i].update(range(o,o+len(d)))
        for i in f.SIZES:
            changed={j for j,(a,b)in enumerate(zip(self.before[i],self.after[i]))if a!=b}
            self.assertLessEqual(changed,allowed[i])
            self.assertEqual(f.sha(self.before[i]),f.HASHES[i])
        self.assertEqual(f.build_owned_copies(self.before,self.assets),self.after)

    def run_native(self,label,memory):
        regs=[0x10000000+i for i in range(32)];regs[0]=0;regs[31]=0x80000000
        m=Machine(words(self.blob,self.asm.base),self.asm.labels[label],regs)
        m.memory.update({self.asm.base+i:v for i,v in enumerate(self.blob)})
        m.memory.update(memory)
        for _ in range(100000):
            if m.pc==regs[31]:break
            m.step()
        else:self.fail('native bounded copy did not return')
        self.assertEqual(m.r[2],1)
        self.assertFalse(m.load_hazards)
        for r in list(range(16,24))+[28,29,30,31]:self.assertEqual(m.r[r],regs[r])
        return m

    def test_native_initializer_and_repeat(self):
        memory={self.addresses[g]+i:v for g,b in self.before.items()for i,v in enumerate(b)}
        m=self.run_native('entry',memory)
        for g,b in self.after.items():
            self.assertEqual(bytes(m.memory[self.addresses[g]+i]for i in range(len(b))),b)
        spans=[(self.addresses[g]+off,len(data))for g,off,data in f.patches(self.assets)]
        self.assertTrue(all(any(start<=a and a+n<=start+size for start,size in spans)for a,n,v in m.writes))
        # A fresh cache restore every battle must be followed by this entry again.
        again=self.run_native('entry',memory)
        self.assertEqual(m.memory,again.memory)

    def test_native_palette_callbacks(self):
        for label,src,dst,count in [('palette_show',0x100,0xb0,16),('digit_hide',0xe2,0xb2,1)]:
            live=0x80285000
            memory={self.addresses[7]+i:v for i,v in enumerate(self.after[7])}
            memory.update({live+i:0xcc for i in range(512)})
            memory.update({0x80100e38+i:v for i,v in enumerate(struct.pack('<I',live))})
            m=self.run_native(label,memory)
            self.assertEqual(bytes(m.memory[live+dst*2+i]for i in range(count*2)),self.after[7][src*2:(src+count)*2])
            self.assertTrue(all(live+dst*2<=a<a+n<=live+(dst+count)*2 for a,n,v in m.writes))

    def test_address_alias_rejected(self):
        bad=dict(self.addresses);bad[7]=bad[1]
        with self.assertRaises(ValueError):init.generate(0x80264000,bad,self.assets)
        with self.assertRaises(ValueError):init.generate(self.addresses[0],self.addresses,self.assets)

if __name__=='__main__':unittest.main()
