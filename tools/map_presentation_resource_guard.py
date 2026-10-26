# SPDX-License-Identifier: MIT
"""Unintegrated read-only MIPS resource pre-admission predicate.

The first three pointer arguments are pinned to original initializer-derived
spans from exact root80061504. Changed roots reject. Texture source is opaque
(including zero), never dereferenced; original upload/future producer lifetime
still requires the external lease/GPU contract.
No GPU completion, result owner, script authentication or publication here.
"""
from resident_loader import Asm,need
from map_display_lease import FIELDS,POOL_BYTES
CALLBACKS={0:0x80124A84,1:0x800E8AE4,2:0x80037F84,10:0x800EAB14}
NATIVE_ROOT=0x80061504
ROOT_FIELD=0x80030A68
# Native initializer-owned spans, NOT arbitrary lowRAM allocator claims.
POINTERS=((0x80116328,'a0',POOL_BYTES,4),(0x80100E38,'a1',0x4000,4),
          (0x800FEBA8,'a2',0x4000,4))
EXPECTED_POINTERS=(NATIVE_ROOT+0x8000,NATIVE_ROOT+0x4000,NATIVE_ROOT)
TEXTURE_SOURCE_FIELD=0x800851B0  # opaque saved value, may legitimately be zero
FORBIDDEN=((0x80116370,0x80157440),(0x801E6000,0x801EBB20),
           (0x80115DCC,0x80115EEC),(0x801576CC,0x801576D4),
           (0x801598C0,0x801598C4)) + tuple((p,p+n)for p,n,_ in FIELDS)

def generate(base):
    need(base%4==0 and 0x80200000<=base<0x80800000,'Explicit highRAM code ownership')
    a=Asm(base);serial=[0]
    def label(s):serial[0]+=1;return s+str(serial[0])
    def read(p,r='t0',width=4):a.li('t7',p);a.load(r,0,'t7',width)
    def equal(p,value,width=4):read(p,width=width);a.ck('t0',value,'reject')
    def zero_mask(p,mask):read(p);a.li('t1',mask);a.rr(36,'t0','t0','t1','and');a.b(5,'t0','zero','reject')
    def pair_rect(p,y):equal(p,y<<16);equal(p+4,(240<<16)|320)
    def either_rect(p):
        read(p);good=label('rect');a.b(4,'t0','zero',good);a.ck('t0',240<<16,'reject');a.label(good)
        equal(p+4,(240<<16)|320)
    a.label('guard')
    equal(ROOT_FIELD,NATIVE_ROOT)
    for (_,reg,_,_),expected in zip(POINTERS,EXPECTED_POINTERS):a.ck(reg,expected,'reject')
    read(TEXTURE_SOURCE_FIELD);a.b(5,'t0','a3','reject')
    for i in range(16):equal(0x80115EAC+4*i,CALLBACKS.get(i,0))
    for p,mask in((0x801576CC,1),(0x801598C0,0x30),(0x801576D0,1),(0x800FE2D0,0x12)):zero_mask(p,mask)
    for i,y in enumerate((0,240)):
        pair_rect(0x80115DCC+92*i,y);equal(0x80115DCC+92*i+8,y<<16)
        pair_rect(0x80115E84+20*i,y)
        for off in(16,17,18):equal(0x80115E84+20*i+off,0,1)
    read(0x800FE334);a.i(11,'t0','t0',2,'sltiu');a.b(4,'t0','zero','reject')
    either_rect(0x800612B0);either_rect(0x8006130C)
    for off in(16,17,18):equal(0x8006130C+off,0,1)
    equal(0x8005B88C,0);equal(0x800612A0,0,1)
    equal(0x800851AC,0x0B);equal(0x80079BC4,(8<<16)|322);equal(0x80079BC8,(240<<16)|60)
    read(0x80116178);a.b(5,'t0','a1','reject')
    for p,reg,size,align in POINTERS:
        read(p);a.b(5,'t0',reg,'reject')
        a.i(12,'t0',reg,align-1,'andi');a.b(5,'t0','zero','reject')
        a.li('t0',0x80030000);a.rr(43,'t0',reg,'t0','sltu');a.b(5,'t0','zero','reject')
        a.li('t0',0x80200000-size);a.rr(43,'t0','t0',reg,'sltu');a.b(5,'t0','zero','reject')
        for lo,hi in FORBIDDEN:
            ok=label('noalias');a.li('t0',hi);a.rr(43,'t0',reg,'t0','sltu');a.b(4,'t0','zero',ok)
            a.add('t0',reg,size);a.li('t1',lo);a.rr(43,'t0','t1','t0','sltu');a.b(5,'t0','zero','reject');a.label(ok)
    for i,(_,left,n,_)in enumerate(POINTERS):
        for _,right,k,_ in POINTERS[i+1:]:
            ok=label('pairdisjoint');a.add('t0',left,n);a.rr(43,'t0',right,'t0','sltu');a.b(4,'t0','zero',ok)
            a.add('t0',right,k);a.rr(43,'t0',left,'t0','sltu');a.b(5,'t0','zero','reject');a.label(ok)
    a.li('v0',1);a.jr('ra')
    a.label('reject');a.li('v0',0);a.jr('ra')
    raw=a.finish();need(base+len(raw)<=0x80800000,'Code range')
    return raw,a
