# SPDX-License-Identifier: MIT
"""Unlinked BOM-only short critical-section guard, not a CD completion emulator.

Sole serialized caller owns state and guarantees release after acquire==1.
CRC/native I/O/waits never execute inside this ownership interval. Remaining
raw-sector FIFO is preserved, not drained. This is a reviewed idle-profile
subset; unknown CD users fall back. SDK status plus MMIO is not a physical
emulator timing proof. Native I_MASK swap acquires; the authenticated fixed hardware register is
restored directly on release, even if its SDK pointer changed while owned.
"""
from resident_loader import Asm,need
SIZE=16;LOCK,MASK,MEDIA=0,4,8
MAGIC=0x424f4d01
WORDS={0x800785ec:0,0x8005bc4c:0,0x8005b920:0x8004b840,
       0x8005b924:0x8004b868,0x8005bc34:0x8004b890,
       0x8005b830:0x1f801074}
BYTES={0x8005bbfc:2,0x8005b930:2,0x8005b940:0xa0,0x8005b941:9}
SAVED=['at','v1','a0','a1','a2','a3']+[f't{i}'for i in range(10)]+['ra']
FRAME=80

def generate(base,state):
    need(base%4==state%4==0 and 0x80200000<=base<state<state+SIZE<=0x80800000,'owned code/state')
    a=Asm(base)
    def read(p,r='t0',width=4):a.li('t6',p);a.load(r,0,'t6',width)
    def write(p,r):a.li('t6',p);a.sw(r,0,'t6')
    def save():
        a.add('sp','sp',-FRAME)
        for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
    def restore():
        for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
        a.add('sp','sp',FRAME);a.jr('ra')
    def check(fail):
        for p,v in WORDS.items():read(p);a.ck('t0',v,fail)
        for p,v in BYTES.items():read(p,width=1);a.ck('t0',v,fail)
        read(0x800fe2d0);a.i(12,'t0','t0',0x220,'andi');a.ck('t0',0x20,fail)
        read(0x8005b938);a.li('t1',0xffffffff);a.b(4,'t0','t1',fail)
        # Native status register reads do not consume response/data FIFO.
        for p,mask in ((0x1f801070,4),(0x1f8010b8,0x01000000),(0x1f8010f4,0x08000000)):
            read(p);a.li('t1',mask);a.rr(36,'t0','t0','t1','and');a.b(5,'t0','zero',fail)
        read(0x1f801800,width=1);a.i(12,'t0','t0',0xb8,'andi');a.ck('t0',0x18,fail)
    a.label('acquire');save();read(state+LOCK);a.b(5,'t0','zero','no')
    read(0x8005b830);a.ck('t0',0x1f801074,'no')
    a.li('a0',0);a.call(0x8004abac);write(state+MASK,'v0')
    a.li('t0',MAGIC);write(state+LOCK,'t0')
    check('acquire_fail')
    read(0x8005b938);write(state+MEDIA,'t0');a.li('v0',1);a.jump('return')
    a.label('acquire_fail');a.li('t0',0);a.sw('t0',72,'sp');a.jump('unlock')
    a.label('no');a.li('v0',0);a.jump('return')
    a.label('release');save();read(state+LOCK);a.ck('t0',MAGIC,'no')
    check('release_fail')
    read(0x8005b938);read(state+MEDIA,'t1');a.b(5,'t0','t1','release_fail')
    a.li('t0',1);a.sw('t0',72,'sp');a.jump('unlock')
    a.label('release_fail');a.sw('zero',72,'sp')
    a.label('unlock');read(state+MASK,'t0');write(state+LOCK,'zero')
    # Native4ABAC semantics at the authenticated register, not a possibly
    # changed SDK pointer on a rejected release path. No poll or IRQ wait.
    a.li('t6',0x1f801074);a.i(41,'t0','t6',0,'sh');a.load('v0',72,'sp')
    a.label('return');restore()
    b=a.finish();need(base+len(b)<=state,'code/state overlap');return b,a
