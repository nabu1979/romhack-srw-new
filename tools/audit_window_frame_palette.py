# SPDX-License-Identifier: MIT
"""Original glyph-raster CPU reconstruction; output artwork stays private.
Full scene/GPU/consumer override coverage is separate.
"""
import sys,struct,json,hashlib
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
ns={}; model=(ROOT/'tools/native_mips.py').read_text().replace('elif fn == 4:', 'elif fn == 7: save(rd, signed(reg(rt)) >> (reg(rs) & 31))\n            elif fn == 4:'); exec(model,ns); Machine=ns['Machine']
b=(ROOT/'private/recovery-v011/iso-files/SLPS_005.50').read_bytes(); assert hashlib.sha256(b).hexdigest()=='71c9794bb0c45c643e4ac12b70352a50da4a7b3965f0b478598043f5f31be0e0'; base=struct.unpack_from('<I',b,0x18)[0]; data=b[2048:]; mem={base+i:v for i,v in enumerate(data)}
code={base+i:struct.unpack_from('<I',data,i)[0] for i in range(0,len(data)-3,4)}
resource=0x800B0DA0;pal=0x800B1DF8;dst=0x801D0000;rec=0x801F0000
words=[sum(mem[pal+i*2+j]<<(8*j) for j in range(2)) for i in range(256)]
assert words[6:10]==[0x9F39,0x8252,0x814A,0x8085]
new=words[:];new[6:10]=[0xB58C,0xA0E6,0x9484,0x9062]
def rgb(w):return tuple(((((w>>s)&31)<<3)|(((w>>s)&31)>>2)) for s in (0,5,10))
def raster(tile,auto=True):
 r=[0]*32;r[4:8]=[tile,dst,0x80,rec];r[29]=0x801FF000;r[31]=0x81234560
 m=Machine(code,0x800D761C,r);m.memory=mem.copy()
 for a in range(0x800FE2D4,0x800FE2D4+96):m.put(a,0,1)
 m.put(0x800FE2D4,resource);m.put(0x800FE2D8,1);m.put(0x800FE2DE,122,2);m.put(rec+8,0x4100 if auto else 0x100)
 for a in range(dst,dst+2048):m.put(a,0,1)
 for i in range(10000):
  if m.pc==r[31]:break
  m.step()
 else:raise AssertionError('timeout')
 out=bytes(m.get(dst+y*256+x,1) for y in range(8) for x in range(8))
 return out,len(m.executed),m.load_hazards
ims=[Image.new('RGB',(16*32,8*32),(16,16,16)) for _ in range(2)]; records=[]
for tile in range(122):
 out,n,h=raster(tile);bank=(mem[resource+20+tile//2]>>(4*(tile&1)))&15
 expected=bytes(((mem[resource+82+tile*32+i//2]>>(4*(i&1)))&15)|(bank<<4) for i in range(64))
 assert out==expected,(tile,out,expected)
 explicit,_,eh=raster(tile|(bank<<10),False); assert explicit==out,(tile,'explicit bank mismatch'); assert not eh
 records.append({'tile':tile,'bank':bank,'changed_pixels':sum(v in range(6,10) for v in out),'instructions':n,'load_hazards':len(h)})
 for im,p in zip(ims,[words,new]):
  t=Image.new('RGB',(8,8));t.putdata([rgb(p[v]) for v in out]);im.paste(t.resize((32,32),Image.Resampling.NEAREST),((tile%16)*32,(tile//16)*32))
outdir=ROOT/'private/research/window-gray';outdir.mkdir(parents=True,exist_ok=True)
for name,im in zip(('native_original','native_gray'),ims):im.save(outdir/(name+'.png'))
json.dump({'boot_sha256':hashlib.sha256(b).hexdigest(),'native_entry':'800D761C','code_sha256':hashlib.sha256(data[0x800D761C-base:0x800D7D40-base]).hexdigest(),'fixture':'source-derived WN4b descriptor slot0; synthetic record flags4100; original native glyph raster only; no GPU/full scene validation','new_words':[f'{x:04X}' for x in new[6:10]],'glyphs':records},open(outdir/'native_preview.json','w'),indent=2)
print('PASS122', 'changed tiles',[x['tile'] for x in records if x['changed_pixels']], 'hazards',sum(x['load_hazards'] for x in records))
