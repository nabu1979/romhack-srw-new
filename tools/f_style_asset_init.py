# SPDX-License-Identifier: MIT
"""Emit bounded native copies for f_style_assets, not a VRAM uploader.

Run entry after every successful pristine asset-cache copy, before lease setup.
Replace the prior MISS addon. Running this once at cold boot is insufficient.
palette_show/digit_hide require the existing live palette lease to be held.
"""
from f_style_assets import patches, SIZES, require
from resident_loader import Asm

def merged_patches(assets):
    out=[]
    for group,offset,data in sorted(patches(assets),key=lambda p:(p[0],p[1])):
        if out and out[-1][0]==group and out[-1][1]+len(out[-1][2])==offset:
            g,o,b=out[-1];out[-1]=(g,o,b+data)
        else:
            require(not out or out[-1][0]!=group or out[-1][1]+len(out[-1][2])<=offset,'overlapping asset patches')
            out.append((group,offset,data))
    return out

def generate(base,groupaddresses,assets,live_palette_pointer=0x80100e38):
    require(isinstance(base,int) and base%4==0 and 0x80200000<=base<0x80800000,'owned aligned code')
    require(set(groupaddresses)==set(SIZES),'exact group address keys')
    spans=[]
    for group,size in SIZES.items():
        addr=groupaddresses[group]
        require(addr%4==0 and 0x80200000<=addr<addr+size<=0x80800000,'owned aligned groups')
        require(all(addr>=b+n or b>=addr+size for b,n in spans),'group alias')
        spans.append((addr,size))
    a=Asm(base);plan=merged_patches(assets)
    a.label('entry')
    for n,(group,offset,data)in enumerate(plan):
        a.addr('t0','data'+str(n));a.li('t1',groupaddresses[group]+offset);a.li('t2',len(data))
        a.label('copy'+str(n));a.load('t3',0,'t0',1);a.i(40,'t3','t1',0,'sb')
        a.add('t0','t0',1);a.add('t1','t1',1);a.add('t2','t2',-1)
        a.b(5,'t2','zero','copy'+str(n))
    a.li('v0',1);a.jr('ra')
    # F06 palette(3100,1100,16): original F row16 -> dedicated control row11.
    # F06 palette(30e2,1102,1): original F row14 color2 -> control row11 color2.
    # F draw 8005BC74..84 adds task CLUT base0x100 to descriptor13.
    # Thus glyphs use F row13, NOT the separately animated row16.
    for name,source,dest,count in (('palette_show',0x100,0xb0,16),('digit_hide',0xe2,0xb2,1)):
        if name=='digit_hide':a.label('palette_hide')
        a.label(name);a.li('t0',groupaddresses[7]+source*2)
        a.li('t1',live_palette_pointer);a.load('t1',0,'t1');a.add('t1','t1',dest*2)
        a.li('t2',count*2);a.label(name+'_copy');a.load('t3',0,'t0',1)
        a.i(40,'t3','t1',0,'sb');a.add('t0','t0',1);a.add('t1','t1',1);a.add('t2','t2',-1)
        a.b(5,'t2','zero',name+'_copy');a.li('v0',1);a.jr('ra')
    for n,(_,_,data)in enumerate(plan):a.data('data'+str(n),data)
    blob=a.finish()
    require(base+len(blob)<=0x80800000 and all(base>=b+n or b>=base+len(blob)for b,n in spans),'code/group overlap')
    a.patch_plan=plan
    return blob,a
