# SPDX-License-Identifier: MIT
"""Reconstruct F06 glyphs from a user's hash-pinned EFFECT.BIN.

No game bytes are embedded here. Pixel/palette equality is a host-side asset
property, NOT evidence of matching rendered frame timings or game operation.
The result is only for the existing privately owned Shin presentation lease.
"""
import hashlib
import struct
from dataclasses import dataclass
import lzb
from map_miss_asset import HASHES as ORIGINAL_HASHES, SIZES as ORIGINAL_SIZES

EFFECT_SHA = '251e15bc09df6782a14e838ce631a404af2741b711cbacae58bd33a2e6390da9'
RESOURCE_SHA = '46a75372d5025cb721fb48f08049f96567b13c55145fa453fe1bb496fdb90630'
META_SHA = '97cf3ed6c712958f6ec3ed1126f54d04b218e93f7cbd5b5baa8b285b8893ab7b'
SIZES = {**ORIGINAL_SIZES, 7:2048}
HASHES = {**ORIGINAL_HASHES, 7:'d3b4b08074505baf8d7ae617b6a6015b2e86a4e510bb4abb19ddf8f4c217b172'}
FRAME_SPRITES = {**dict(zip(range(53,63),range(183,193))),63:181,64:182,
                 **dict(zip(range(65,70),range(193,198)))}
# Source bank1 keeps all 17 original F palettes. The nine synthetic *masks*
# reproduce F's per-color fill algorithm, not an approximated color gradient.
MASK_COLOR_INDEX = 0x200
NUMBER_CONFIG = (1,0,0xb2,1,0xd2,0,1,0)
GAUGE_CONFIG = (0x38,0,0x78,1,0,2,8,0)

def sha(b): return hashlib.sha256(b).hexdigest()
def require(ok,why):
    if not ok: raise ValueError(why)

@dataclass(frozen=True)
class Sprite:
    index:int
    width:int
    height:int
    anchor_x:int
    anchor_y:int
    palette:int
    pixels:tuple

@dataclass(frozen=True)
class Assets:
    sprites:dict
    palettes:tuple
    metadata:bytes
    resource_sha256:str

def extract(effect):
    """EFFECT entry179 has a two-byte uncompressed prefix then native LZB.

    Archive pointers are relative to each pointer's position (not file base).
    Metadata reconstruction independently matches the F06 VRAM-cache receipt.
    """
    require(sha(effect)==EFFECT_SHA,'original F EFFECT.BIN identity')
    table=179*8
    start=table+struct.unpack_from('<I',effect,table)[0]
    end=table+4+struct.unpack_from('<I',effect,table+4)[0]
    require((start,end)==(0x21a6f4,0x2206fe),'F archive entry179 bounds')
    stream=lzb.decode(effect[start+2:end],max_output=100000)
    data=effect[start:start+2]+stream.data
    require(len(data)==81108 and sha(data)==RESOURCE_SHA,'F map sprite resource identity')
    count=struct.unpack_from('>H',data,2)[0]
    require(count==199,'F sprite descriptor count')
    palette_header=4+count*16
    require(struct.unpack_from('>HH',data,palette_header)==(0,272),'F palette extent')
    palettes=[]
    for row in range(17):
        source=struct.unpack_from('>16H',data,palette_header+4+row*32)
        # Original F 800D45E4: first entry transparent; remaining BE words
        # become LE words with bit15 set. Do not substitute standard RGB colors.
        palettes.append((0,)+tuple(c|0x8000 for c in source[1:]))
    sprites={};metadata=bytearray()
    for index in range(181,198):
        offset,uv,yp,w,h,ax,ay=struct.unpack_from('>I6H',data,4+index*16)
        stride=((w+7)//8)*4
        require(0<w<=16 and 0<h<=16 and offset+stride*h<=len(data),'F glyph bounds')
        rows=[]
        for y in range(h):
            row=[]
            for value in data[offset+y*stride:offset+(y+1)*stride]:
                row.extend((value>>4,value&15))
            rows.append(tuple(row[:w]))
        palette=yp&255
        require(palette<17,'F palette index')
        sprites[index]=Sprite(index,w,h,ax,ay,palette,tuple(rows))
        # F common graphics bank registration resolves these sprites to page5.
        metadata.extend(struct.pack('<HH4BhhH',5,palette,(uv>>4)&255,
                                    yp>>8,w,h,ax,ay,0))
    metadata.extend(b''.join(struct.pack('<16H',*p) for p in palettes))
    require(sha(metadata)==META_SHA,'F06 original descriptor/palette cache equality')
    return Assets(sprites,tuple(palettes),bytes(metadata),sha(data))

def miss_pixels():
    """Same self-authored F06 3x5 lettering, one-pixel down/right shadow.

    Uses F palette13 white index2 and near-black index1. Blank padding is
    transparent; the 16x16 frame anchor(7,10) matches F's run descriptors.
    """
    rows=((5,7,7,5,5),(7,2,2,2,7),(7,4,7,1,7),(7,4,7,1,7))
    out=[[0]*16 for _ in range(16)]
    for shadow in (True,False):
        for c,letter in enumerate(rows):
            for y,bits in enumerate(letter):
                for x in range(3):
                    if bits&(4>>x):out[y+int(shadow)][c*4+x+int(shadow)]=1 if shadow else 2
    return tuple(tuple(r)for r in out)

def patches(assets):
    """Sparse (group,offset,bytes) edits applied AFTER pristine asset-cache copy.

    Caller must replace the old MISS addon, not run it after this initializer.
    Texture cells192..209, metadata grid row60, frames53..69/127 and palette
    rows7..11/15 belong exclusively to this presentation. Other groups survive.
    """
    require(isinstance(assets,Assets) and sha(assets.metadata)==META_SHA,'validated F assets required')
    result=[]
    def tile(tid,pixels):
        x=(tid%15)*16;y=(tid//15)*16
        require(y+16<=240,'owned tile extent')
        for yy in range(16):
            row=pixels[yy] if yy<len(pixels) else ()
            row=tuple(row)+(0,)*(16-len(row))
            result.append((0,(y+yy)*120+x//2,bytes(row[i]|row[i+1]<<4 for i in range(0,16,2))))
    for n,(frame,index) in enumerate(sorted(FRAME_SPRITES.items())):
        s=assets.sprites[index];tid=192+n
        tile(tid,s.pixels)
        palette=10 if frame<=64 else {13:7,14:8,15:9}[s.palette]
        result.append((2,60*128+n*2,struct.pack('<H',tid|(palette<<8))))
        result.append((3,frame*8,struct.pack('<4B2h',n,60,n+1,61,s.anchor_x,s.anchor_y)))
    tile(209,miss_pixels())
    result.extend(((2,60*128+34,struct.pack('<H',209|(15<<8))),
                   (3,127*8,struct.pack('<4B2h',17,60,18,61,7,10))))
    for src,dst in ((13,7),(14,8),(15,9),(13,10),(16,11),(13,15)):
        result.append((1,dst*32,struct.pack('<16H',*assets.palettes[src])))
    result.append((7,0,b''.join(struct.pack('<16H',*p)for p in assets.palettes)))
    fill,empty=assets.palettes[13][7],assets.palettes[16][12]
    for filled in range(9):
        colors=[fill]*filled+[empty]*(8-filled)+[0]*8
        result.append((7,(MASK_COLOR_INDEX+filled*16)*2,struct.pack('<16H',*colors)))
    for group,offset,data in result:
        require(offset>=0 and offset+len(data)<=SIZES[group],'patch exceeds group')
    return result

def build_owned_copies(groups,assets):
    require(set(groups)==set(SIZES),'exact owned groups0,1,2,3,7 required')
    for i,size in SIZES.items():
        require(len(groups[i])==size and sha(groups[i])==HASHES[i],f'original group{i} identity')
    out={i:bytearray(groups[i])for i in groups}
    for i,off,data in patches(assets):out[i][off:off+len(data)]=data
    return {i:bytes(b)for i,b in out.items()}
