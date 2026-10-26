# SPDX-License-Identifier: MIT
"""Self-authored MISS bitmap in verified, privately owned MAP UI copies.

This does not patch ROM, publish globals, upload VRAM, or start a task.
Only frames 53..62, 65, 66 and new 127 may use the resulting copy.
The parent presentation lease must own/restore texture, CLUT and metadata.
"""
from __future__ import annotations
import hashlib
import struct

SIZES = {0:28800, 1:2048, 2:8192, 3:2048}
HASHES = {
 0:'091d654e3225debc94c064a6bad1b46f2cef05cb75510dac9569fafbb3e55412',
 1:'264df27184a23b3cede11cd76a5e3dc4dc29a7e0352db91f7987708a4206ed8d',
 2:'0ffa54f34541c6bdd92c5ad6bac9ace0f07cca271af1203dd40c9a74332be4ed',
 3:'c5417a7a30caa893d576edbc4acd91e8ca0910966d303ae4b5887bc003d2617a'}
FRAME = 127
TILES = (210,211)
RECT = (0,224,32,16)
CLUT_ROW = 15
PROTECTED_FRAMES = (*range(53,63),65,66)
# Original 5x7 artwork written for this feature; not extracted game glyphs.
LETTERS = {
 'M':('10001','11011','10101','10101','10001','10001','10001'),
 'I':('11111','00100','00100','00100','00100','00100','11111'),
 'S':('01111','10000','10000','01110','00001','00001','11110')}

def bitmap():
    """32x16 indices: transparent 0, opaque near-black outline 1, white 2."""
    p = [[0]*32 for _ in range(16)]
    ink=set()
    for n,c in enumerate('MISS'):
        for y,row in enumerate(LETTERS[c]):
            for x,b in enumerate(row):
                if b=='1': ink.add((4+n*6+x,4+y))
    for x,y in ink:
        for dx in (-1,0,1):
            for dy in (-1,0,1):p[y+dy][x+dx]=1
    for x,y in ink:p[y][x]=2
    return tuple(tuple(row)for row in p)

def cells(group2,group3,frame):
    x,y,X,Y=group3[frame*8:frame*8+4]
    if not (0<=x<X<=64 and 0<=y<Y<=64):raise ValueError('invalid frame grid')
    return [(yy*128+xx*2,struct.unpack_from('<H',group2,yy*128+xx*2)[0])
            for yy in range(y,Y)for xx in range(x,X)]

def build_owned_copies(groups):
    """Return new immutable groups 0..3, fail closed for any unknown original."""
    for i in SIZES:
        if len(groups[i])!=SIZES[i] or hashlib.sha256(groups[i]).hexdigest()!=HASHES[i]:
            raise ValueError(f'original group {i} identity mismatch')
    for f in PROTECTED_FRAMES:
        for off,w in cells(groups[2],groups[3],f):
            if off in (8064,8066) or w&255 in TILES or ((w>>8)&15)==CLUT_ROW:
                raise ValueError('protected frame overlaps MISS ownership')
    out={i:bytearray(groups[i])for i in SIZES}
    for y,row in enumerate(bitmap()):
        for x in range(0,32,2):
            out[0][(224+y)*120+x//2]=row[x]|row[x+1]<<4
    # Row15 only. 0x0421 is opaque near-black; 0x0000 is transparent on PS1.
    struct.pack_into('<16H',out[1],CLUT_ROW*32,0,0x0421,0x7fff,*([0]*13))
    struct.pack_into('<2H',out[2],63*128,TILES[0]|CLUT_ROW<<8,TILES[1]|CLUT_ROW<<8)
    struct.pack_into('<4B2h',out[3],FRAME*8,0,63,2,64,0,0)
    return {i:bytes(v)for i,v in out.items()}

def generate(base, groupaddresses):
    """Emit MIPS addon for caller-verified owned decoded groups, returns(blob,Asm).

    Compile-time address contract: distinct aligned groups and code in KSEG0
    expanded RAM [80200000,80800000). Runtime preflight/serialization/ownership
    are caller obligations. Does not read original game bytes or publish VALID.
    Returns v0=1; clobbers only a0,a1,t0..t4,v0. No stack or callee-saved writes.
    """
    from resident_loader import Asm
    if type(base)is not int or base&3 or not 0x80200000<=base<0x80800000:
        raise ValueError('code must be aligned owned expanded RAM')
    if set(groupaddresses)!=set(SIZES):raise ValueError('exact groups0..3 required')
    spans=[]
    for i,n in SIZES.items():
        p=groupaddresses[i]
        if type(p)is not int or p&3 or not 0x80200000<=p<p+n<=0x80800000:
            raise ValueError('group must be aligned owned expanded RAM')
        if any(p<q+m and q<p+n for q,m in spans):raise ValueError('group alias')
        spans.append((p,n))
    a=Asm(base)
    patches=[]
    # Compact self-authored image only, expanded to the original row stride.
    pixels=bytes(row[x]|row[x+1]<<4 for row in bitmap()for x in range(0,32,2))
    for y in range(16):patches.append((groupaddresses[0]+(224+y)*120,pixels[y*16:y*16+16]))
    patches.extend([(groupaddresses[1]+480,struct.pack('<16H',0,0x0421,0x7fff,*([0]*13))),
                    (groupaddresses[2]+8064,struct.pack('<2H',0xfd2,0xfd3)),
                    (groupaddresses[3]+1016,struct.pack('<4B2h',0,63,2,64,0,0))])
    # Each four-byte copy executes exact payload loads; no original assets inline.
    for i,(dst,payload) in enumerate(patches):
        a.addr('t0','patch'+str(i));a.li('t1',dst);a.li('t2',len(payload)//4)
        a.label('copy'+str(i));a.load('t3',0,'t0');a.sw('t3',0,'t1')
        a.add('t0','t0',4);a.add('t1','t1',4);a.add('t2','t2',-1)
        a.b(5,'t2','zero','copy'+str(i))
    a.li('v0',1);a.jr('ra')
    for i,(_,payload)in enumerate(patches):a.data('patch'+str(i),payload)
    blob=a.finish()
    if base+len(blob)>0x80800000 or any(base<p+n and p<base+len(blob)for p,n in spans):
        raise ValueError('code/data overlaps decoded groups or RAM end')
    return blob,a
