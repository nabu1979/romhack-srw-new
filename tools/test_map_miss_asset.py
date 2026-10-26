# SPDX-License-Identifier: MIT
"""Private-input bounded asset-copy tests, not a GPU/gameplay test."""
import hashlib,json,struct,sys,unittest
from pathlib import Path
import lzb
from map_miss_asset import *
ROOT=Path(__file__).resolve().parents[1]
from private_test_inputs import read_original_asset

def originals():
    b=read_original_asset('MAP/ANIME.DAT')
    assert hashlib.sha256(b).hexdigest()=='3e84355e6f8af80f3d67bad02a6f6f260d884cacca3450c1d572bd35d922c858'
    return {i:lzb.decode(b[s:e]).data for i,s,e in
            [(0,4,15438),(1,15442,16032),(2,16036,16904),(3,16908,17538)]}

def native_uv(tile):
    from native_mips import Machine,words
    b=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes()
    assert hashlib.sha256(b).hexdigest()=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
    b=b[2048:];r=[0]*32;r[16]=0x80220000;r[29]=0x80230000;r[7]=0x80240020
    m=Machine(words(b,0x80030000),0x8003AA70,r)
    m.memory.update({0x80030000+i:v for i,v in enumerate(b)})
    m.put(r[29]+0x4010,tile,1);m.put(r[29]+0x4011,15,1)
    m.put(r[16]+0x136,0x4000,2);m.put(r[16]+0x13c,0);m.put(r[16]+0x140,0)
    m.writes.clear()
    for _ in range(200):
        if m.pc==0x8003ABA0:break
        m.step()
    else:raise AssertionError('native UV fragment budget')
    assert not m.load_hazards
    assert m.get(r[7]-0x12,2)==0x400f
    uv=[m.get(r[7]+k,1)for k in (-0x14,-0x13,-0xc,-0xb,4,5,-4,-3)]
    x=8+(tile-210)*16
    assert uv==[x,232,x+16,232,x+16,248,x,248],uv
    assert all(0x80240000<=a<0x80240028 for a,n,v in m.writes)
    return {'tile':tile,'uv_corners':uv,'clut':0x400f,'instructions':len(m.executed)}

def check():
    before=originals();out=build_owned_copies(before)
    assert before==originals()  # no input mutation, no filesystem output
    allowed={0:{(224+y)*120+x for y in range(16)for x in range(16)},
             1:set(range(480,512)),2:set(range(8064,8068)),3:set(range(1016,1024))}
    changes={}
    for i in SIZES:
        changed={n for n,(a,b)in enumerate(zip(before[i],out[i]))if a!=b}
        assert changed<=allowed[i];changes[str(i)]=len(changed)
    boot=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes()[2048:]
    for tid,x in zip(TILES,(0,16)):
        uv=boot[0x674+tid*4:0x678+tid*4]
        assert tuple(uv)==(8+x,24+x,232,248)
    for f in PROTECTED_FRAMES:
        assert cells(before[2],before[3],f)==cells(out[2],out[3],f)
        assert before[3][f*8:f*8+8]==out[3][f*8:f*8+8]
        for _,word in cells(out[2],out[3],f):
            tid=word&255;u,U,v,V=boot[0x674+tid*4:0x678+tid*4]
            for yy in range(v-8,V-8):
                lo=yy*120+(u-8)//2;hi=yy*120+(U-8)//2
                assert before[0][lo:hi]==out[0][lo:hi]
            row=(word>>8)&15
            assert before[1][row*32:row*32+32]==out[1][row*32:row*32+32]
    assert cells(out[2],out[3],FRAME)==[(8064,0xfd2),(8066,0xfd3)]
    assert build_owned_copies(before)==out
    return {'changed_byte_counts':changes,'frame':FRAME,'tile_ids':list(TILES),
            'native_uv_checks':[native_uv(t)for t in TILES],'pixel_rect':list(RECT),'clut_row':CLUT_ROW,'protected_frames':list(PROTECTED_FRAMES),
            'output_sha256':{str(i):hashlib.sha256(v).hexdigest()for i,v in out.items()}}

def native_frame_geometry():
    from native_mips import Machine,words
    frame=build_owned_copies(originals())[3][FRAME*8:FRAME*8+8]
    b=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes()[2048:]
    r=[0]*32;r[2]=0x80250000;r[17]=0x80251000;r[18]=0x80252000
    m=Machine(words(b,0x80030000),0x800391A8,r)
    m.memory.update({r[2]+i:v for i,v in enumerate(frame)});m.put(r[17],0)
    for _ in range(200):
        if m.pc==0x800393F4:break
        m.step()
    else:raise AssertionError('frame geometry budget')
    xy=[(m.get(r[18]+n),m.get(r[18]+n+4))for n in (0,16,32,48)]
    assert xy==[(0,0),(32*256,0),(0,16*256),(32*256,16*256)],xy
    assert m.get(0x1f800154)==2 and m.get(0x1f800158)==1
    assert not m.load_hazards
    return {'local_vertices_fixed8':xy,'instructions':len(m.executed),
            'grid_row63_does_not_shift_local_screen_geometry':True}

def native_addon():
    from native_mips import Machine,words
    base=0x80530000;addresses={0:0x80516000,1:0x8051d080,2:0x8051d880,3:0x8051f880}
    original=originals();expected=build_owned_copies(original);blob,a=generate(base,addresses)
    regs=[(i*0x10203)&0xffffffff for i in range(32)];regs[0]=0;regs[31]=0x81234560
    m=Machine(words(blob,base),base,regs.copy())
    m.memory.update({base+i:v for i,v in enumerate(blob)})
    for g,p in addresses.items():m.memory.update({p+i:v for i,v in enumerate(original[g])})
    for _ in range(5000):
        if m.pc==0x81234560:break
        m.step()
    else:raise AssertionError('addon budget')
    assert m.r[2]==1 and not m.load_hazards
    assert all(m.r[i]==regs[i]for i in range(32)if i not in (2,8,9,10,11))
    for g,p in addresses.items():assert bytes(m.memory[p+i]for i in range(SIZES[g]))==expected[g]
    allowed={addresses[0]+(224+y)*120+x for y in range(16)for x in range(16)}
    for g,start,end in [(1,480,512),(2,8064,8068),(3,1016,1024)]:allowed.update(range(addresses[g]+start,addresses[g]+end))
    assert all(set(range(p,p+n))<=allowed for p,n,v in m.writes)
    assert bytes(m.memory[base+i]for i in range(len(blob)))==blob
    return {'code_bytes':len(blob),'code_sha256':hashlib.sha256(blob).hexdigest(),
            'instructions':len(m.executed),'stores':len(m.writes),'host_byte_exact':True,
            'writes_only_owned_patch_ranges':True,'stack_ra_callee_saved_preserved':True,
            'synthetic_layout':{str(k):hex(v)for k,v in addresses.items()}}

class MissAssetTests(unittest.TestCase):
    def test_copy_geometry_and_preservation(self):check()
    def test_reject_unknown_assets(self):
        for i in SIZES:
            g=originals();v=bytearray(g[i]);v[0]^=1;g[i]=bytes(v)
            with self.assertRaises(ValueError):build_owned_copies(g)
    def test_native_addon(self):native_addon()
    def test_native_frame_geometry(self):native_frame_geometry()
    def test_address_rejection(self):
        good={0:0x80516000,1:0x8051d080,2:0x8051d880,3:0x8051f880}
        for base,g in [(0x80090000,good),(0x80516000,good),(0x807ffffc,good),
                       (0x80530000,{**good,1:good[0]}),(0x80530000,{**good,3:0x807ffffc}),
                       (0x80530000,{**good,2:0x80150000}),(0x80530001,good)]:
            with self.assertRaises(ValueError):generate(base,g)
    def test_artwork(self):
        p=bitmap();self.assertEqual((len(p),len(p[0])),(16,32))
        self.assertTrue(all(x in (0,1,2)for row in p for x in row))
        for n,c in enumerate('MISS'):
            for y,row in enumerate(LETTERS[c]):
                for x,b in enumerate(row):self.assertEqual(p[4+y][4+n*6+x]==2,b=='1')

if __name__=='__main__':unittest.main()
