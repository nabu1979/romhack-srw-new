# SPDX-License-Identifier: MIT
"""Short read-only CD/SPU profile probe; IRQs restored before any raw copy.

No TestEvent, FIFO read, completion injection, polling or transfer is performed.
The serialized main-thread reader owns staging; the approved IRQ callbacks only
signal native events. Unknown/custom CD/SPU transfer profiles use original I/O.
This predicate does not emulate hardware timing or promise global quiescence.
"""
from resident_loader import Asm, need
from bom_cd_idle_guard import WORDS, BYTES
SPU_WORDS={0x80059e28:1,0x80059e84:0,0x80059e2c:0}
SAVED=['at','v1','a0','a1','a2','a3']+[f't{i}' for i in range(10)]+['ra']
FRAME=80

def generate(base):
    need(base%4==0 and 0x80200000<=base<0x80800000,'code range')
    a=Asm(base)
    def read(p,r='t0',width=4):a.li('t6',p);a.load(r,0,'t6',width)
    a.label('entry');a.add('sp','sp',-FRAME)
    for i,r in enumerate(SAVED):a.sw(r,4*i,'sp')
    read(0x8005b830);a.ck('t0',0x1f801074,'unlocked_no')
    a.li('a0',0);a.call(0x8004abac);a.sw('v0',68,'sp')
    for p,v in {**WORDS,**SPU_WORDS}.items():read(p);a.ck('t0',v,'no')
    for p,v in BYTES.items():read(p,width=1);a.ck('t0',v,'no')
    read(0x800fe2d0);a.i(12,'t0','t0',0x220,'andi');a.ck('t0',0x20,'no')
    read(0x8005b938);a.li('t1',0xffffffff);a.b(4,'t0','t1','no')
    for p,mask in ((0x1f801070,4),(0x1f8010b8,0x1000000),
                   (0x1f8010c8,0x1000000),(0x1f8010f4,0x18000000)):
        read(p);a.li('t1',mask);a.rr(36,'t0','t0','t1','and');a.b(5,'t0','zero','no')
    read(0x1f801800,width=1);a.i(12,'t0','t0',0xb8,'andi');a.ck('t0',0x18,'no')
    a.li('v0',1);a.jump('unlock')
    a.label('no');a.li('v0',0)
    a.label('unlock');a.load('t0',68,'sp');a.li('t6',0x1f801074);a.i(41,'t0','t6',0,'sh');a.jump('return')
    a.label('unlocked_no');a.li('v0',0)
    a.label('return')
    for i,r in enumerate(SAVED):a.load(r,4*i,'sp')
    a.add('sp','sp',FRAME);a.jr('ra')
    b=a.finish();need(base+len(b)<=0x80800000,'code end');return b,a
