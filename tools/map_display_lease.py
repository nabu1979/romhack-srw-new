# SPDX-License-Identifier: MIT
"""Unintegrated CPU binding lease, NOT a GPU/VRAM transaction.

Caller must authenticate assets and callback/VM owner; drain GPU and back up
VRAM before setup. After task/GPU retirement call restore_palette_only, retain
owned pool through native palette callbacks and next-frame CLUT upload/fence,
then restore VRAM/fence and call restore. No GPU calls here.
Caller serializes all phases. Palette callbacks must have independently proved
compatible source/destination ownership; this module cannot certify that.
"""
from resident_loader import Asm
# address,size,label. Exact known component CPU fields only.
FIELDS=((0x80116328,4,'pool pointer'),(0x8015BA9C,8,'queue current'),
 (0x801598A0,13,'position and display config'),(0x80159B80,7,'palette config'),
 (0x8015CEE4,1,'scroll copy x'),(0x8015CEE8,1,'scroll copy y'),
 (0x800FEB38,96,'graphics interpreter scratch'),(0x800FDC14,13,'number scratch'),
 (0x80100E38,4,'palette base pointer'),(0x801160F8,8,'source banks0/1'),
 (0x80116178,4,'destination bank32'),(0x800843D8,4,'metadata0 tiles'),
 (0x80081FC8,4,'metadata0 frames'),(0x80080DB0,3,'texture mapping0'),
 (0x800851AC,8,'texture owner0'),(0x80079BC4,8,'texture rect0'))
OFFSETS={};n=64
for address,size,_ in FIELDS:
    n=(n+3)&~3;OFFSETS[address]=n;n+=size
PALETTE_SNAPSHOT=n
STATE_BYTES=(n+512+3)&~3
POOL_BYTES=96*256
DEFAULT=dict(base=0x80580000,state=0x80584000,pool=0x80585000,
 texture=0x80590000,palette0=0x80598000,tiles=0x80599000,
 frames=0x8059b000,palette7=0x8059c000,end=0x805a0000)

def generate(**overrides):
    c={**DEFAULT,**overrides}
    if set(c)!=set(DEFAULT):raise ValueError('unknown layout field')
    spans=[(c['base'],c['state'],'code'),(c['state'],c['state']+STATE_BYTES,'state'),
           (c['pool'],c['pool']+POOL_BYTES,'pool')]
    for key,size in (('texture',28800),('palette0',2048),('tiles',8192),('frames',2048),('palette7',2048)):
        spans.append((c[key],c[key]+size,key))
    if any(lo&3 or not 0x80200000<=lo<hi<=c['end']<=0x80800000 for lo,hi,_ in spans):raise ValueError('bounded aligned highRAM layout')
    if any(a<d and b>z for i,(a,b,_) in enumerate(spans) for z,d,_ in spans[i+1:]):raise ValueError('owner overlap')
    if c['pool']&255:raise ValueError('pool alignment')
    a=Asm(c['base']);state=c['state'];pool=c['pool']
    def read(addr,reg='t0'):
        a.li('t6',addr);a.load(reg,0,'t6')
    def write(addr,reg):
        a.li('t6',addr);a.sw(reg,0,'t6')
    def check(addr,value):read(addr);a.ck('t0',value,'reject')
    def copy(src,dst,size,label):
        # src/dst may be saved runtime pointer register names.
        a.mov('t0',src) if isinstance(src,str) else a.li('t0',src)
        a.mov('t1',dst) if isinstance(dst,str) else a.li('t1',dst)
        a.li('t2',size);a.label(label)
        a.load('t3',0,'t0',1);a.i(40,'t3','t1',0,'sb')
        a.add('t0','t0',1);a.add('t1','t1',1);a.add('t2','t2',-1);a.b(5,'t2','zero',label)
    def empty_pool(label):
        a.li('t0',pool);a.li('t1',POOL_BYTES//4);a.label(label)
        a.load('t2',0,'t0');a.b(5,'t2','zero','reject')
        a.add('t0','t0',4);a.add('t1','t1',-1);a.b(5,'t1','zero',label)
    def lowram(reg,size,alignment):
        a.i(12,'t0',reg,alignment-1,'andi');a.b(5,'t0','zero','reject')
        a.li('t0',0x80030000);a.rr(43,'t0',reg,'t0','sltu');a.b(5,'t0','zero','reject')
        a.li('t0',0x80200000-size);a.rr(43,'t0','t0',reg,'sltu');a.b(5,'t0','zero','reject')
    # setup(a0=nonzero owner token,a1=expected oldpool,a2=expected palettebase,
    #       a3=expected original texture owner flags). All rejects before write.
    a.label('setup');a.b(4,'a0','zero','reject');check(state,0);check(state+4,0)
    lowram('a1',POOL_BYTES,4);lowram('a2',512,4)
    # Reject dynamic aliases to prevent a binding write from touching oldpool.
    for reg,size in (('a1',POOL_BYTES),('a2',512)):
        for index,(addr,n,_) in enumerate(FIELDS):
            safe=f'alias_{reg}_{index}'
            a.li('t0',addr+n);a.rr(43,'t0',reg,'t0','sltu');a.b(4,'t0','zero',safe)
            a.add('t0',reg,size);a.li('t1',addr);a.rr(43,'t0','t1','t0','sltu');a.b(5,'t0','zero','reject');a.label(safe)
    a.add('t0','a2',512);a.rr(43,'t0','a1','t0','sltu');a.b(4,'t0','zero','dynamic_disjoint')
    a.add('t0','a1',POOL_BYTES);a.rr(43,'t0','a2','t0','sltu');a.b(5,'t0','zero','reject');a.label('dynamic_disjoint')
    read(0x80116328);a.b(5,'t0','a1','reject')
    read(0x80100E38);a.b(5,'t0','a2','reject')
    read(0x80116178);a.b(5,'t0','a2','reject')
    read(0x800851AC);a.b(5,'t0','a3','reject')
    a.i(12,'t0','a3',1,'andi');a.b(4,'t0','zero','reject')
    a.li('t0',~0x3f&0xffffffff);a.rr(36,'t0','a3','t0','and');a.b(5,'t0','zero','reject')
    # Native type0, render-mode not5/7: (pageX*64+2,pageY*256+8,60,240).
    a.shift(2,'t0','a3',1);a.i(12,'t0','t0',15,'andi');a.shift(0,'t0','t0',6);a.add('t0','t0',2)
    a.shift(2,'t1','a3',5);a.i(12,'t1','t1',1,'andi');a.shift(0,'t1','t1',8);a.add('t1','t1',8)
    a.shift(0,'t1','t1',16);a.rr(37,'t4','t0','t1','or')
    read(0x80079BC4);a.b(5,'t0','t4','reject');check(0x80079BC8,(240<<16)|60)
    empty_pool('check_empty_start')
    # Snapshot no original writes until all admission checks complete.
    write(state+4,'a0');write(state+8,'a1');write(state+12,'a2');write(state+16,'a3');write(state+20,'zero')
    for addr,size,_ in FIELDS:copy(addr,state+OFFSETS[addr],size,'save_'+hex(addr))
    copy('a2',state+PALETTE_SNAPSHOT,512,'save_palette')
    for addr,key in ((0x801160F8,'palette0'),(0x801160FC,'palette7'),(0x800843D8,'tiles'),(0x80081FC8,'frames'),(0x800851B0,'texture')):
        a.li('t0',c[key]);write(addr,'t0')
    a.li('t6',0x80080DB0)
    for i in range(3):a.i(40,'zero','t6',i,'sb')
    copy(c['palette0'],'a2',512,'install_palette')
    # Only pointer changes oldpool ownership; original pool bytes never touched.
    a.li('t0',pool);write(0x80116328,'t0')
    a.li('v0',1);write(state,'v0');a.jr('ra')
    # Only the caller can prove intervening native CLUT upload/fence. This
    # explicit first stage prevents accidental same-call pool return.
    a.label('validate_active');a.li('t8',2);a.jump('restore_checks')
    a.label('restore_palette_only');a.li('t8',1);a.jump('restore_checks')
    a.label('restore');a.li('t8',0);check(state+20,1)
    a.label('restore_checks');check(state,1);a.b(4,'a0','zero','reject')
    read(state+4);a.b(5,'t0','a0','reject');check(0x80116328,pool)
    read(state+12,'t4');read(0x80100E38);a.b(5,'t0','t4','reject')
    read(0x80116178);a.b(5,'t0','t4','reject')
    read(state+16,'t4');read(0x800851AC);a.b(5,'t0','t4','reject')
    for addr,key in ((0x801160F8,'palette0'),(0x801160FC,'palette7'),(0x800843D8,'tiles'),(0x80081FC8,'frames'),(0x800851B0,'texture')):check(addr,c[key])
    for i in range(3):
        a.li('t6',0x80080DB0);a.load('t0',i,'t6',1);a.b(5,'t0','zero','reject')
    for i in (0,4):
        read(state+OFFSETS[0x80079BC4]+i,'t4');read(0x80079BC4+i);a.b(5,'t0','t4','reject')
    a.li('t0',2);a.b(4,'t8','t0','validate_success')
    empty_pool('check_empty_return')
    read(state+12,'t5');copy(state+PALETTE_SNAPSHOT,'t5',512,'restore_palette')
    a.b(4,'t8','zero','restore_fields')
    a.li('v0',1);write(state+20,'v0');a.jr('ra')
    a.label('restore_fields')
    for addr,size,_ in FIELDS[1:]:copy(state+OFFSETS[addr],addr,size,'restore_'+hex(addr))
    copy(state+OFFSETS[0x80116328],0x80116328,4,'restore_pool_last')
    write(state+20,'zero');write(state+4,'zero');write(state,'zero');a.li('v0',1);a.jr('ra')
    a.label('validate_success');a.li('v0',1);a.jr('ra')
    a.label('reject');a.li('v0',0);a.jr('ra')
    blob=a.finish()
    if c['base']+len(blob)>c['state']:raise ValueError('code capacity')
    return blob,a,c
