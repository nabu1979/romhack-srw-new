# SPDX-License-Identifier: MIT
"""UNINTEGRATED, source-only early final-confirmation buffer; no installed hooks.

Caller authenticates prompt/GEN/root/full stack ownership BEFORE EVERY operation,
resets on any ownership/read failure, and serializes calls on the main thread.
This module cannot validate pad connectivity or authenticate a VM context.

Labels begin/sample take a0=port-1 mapped HELD (not native repeat/edge output).
consume/reset take no arguments. All registers except v0 are preserved, including HI/LO and SP.
begin returns 1 when opened, 0 if already active/busy; first held sample never
creates an event, but an authenticated neutral sample arms. sample returns the
pending value (0/20/80/40), consume returns it ONCE and closes, reset returns 1.
Inactive/busy sample/consume return 0 without writes. BUSY guards nested calls,
not concurrent threads or an interrupt occurring before lock acquisition.

Policy awaiting integration: exclusive fresh Circle20/Square80 first wins;
exclusive fresh Cancel40 overrides either and is sticky until consume/reset.
Mixed/directional input clears a non-cancel pending event and disarms. Holding,
repeat polling and a different confirmation do not replace a pending decision.
No frame counter, game globals, BIOS calls, sound, or IRQ changes are used.
"""
from resident_loader import Asm, need
ACTIVE, PREV, ARMED, PENDING, CONSUMED, BUSY = range(0,24,4)
STATE_SIZE=24
SAVED=('t0','t1','t2','t3')

def generate(base,state):
    need(base%4==0 and state%4==0,'aligned code/state')
    need(0x80200000<=base<0x80800000,'expanded code')
    need(0x80210000<=state<=0x80800000-STATE_SIZE,'expanded owned state')
    a=Asm(base)
    def entry(name,active=False):
        a.label(name);a.add('sp','sp',-16)
        for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
        a.li('t3',state);a.li('v0',0);a.load('t0',BUSY,'t3');a.b(5,'t0','zero','return')
        if active:
            a.load('t0',ACTIVE,'t3');a.li('t1',1);a.b(5,'t0','t1','return')
    def lock():a.li('t0',1);a.sw('t0',BUSY,'t3')
    entry('begin');a.load('t0',ACTIVE,'t3');a.b(5,'t0','zero','return');lock()
    a.sw('t0',ACTIVE,'t3');a.sw('a0',PREV,'t3')
    for off in(ARMED,PENDING,CONSUMED):a.sw('zero',off,'t3')
    a.b(5,'a0','zero','begun');a.sw('t0',ARMED,'t3')
    a.label('begun');a.li('v0',1);a.jump('unlock')
    entry('sample',True);lock();a.load('t1',PREV,'t3');a.sw('a0',PREV,'t3')
    a.load('v0',PENDING,'t3');a.li('t0',0x40);a.b(4,'v0','t0','unlock')
    a.b(4,'a0','zero','neutral')
    for val in(0x20,0x80,0x40):
        a.li('t0',val);a.b(4,'a0','t0','exclusive')
    a.sw('zero',ARMED,'t3');a.sw('zero',PENDING,'t3');a.li('v0',0);a.jump('unlock')
    a.label('neutral');a.li('t0',1);a.sw('t0',ARMED,'t3');a.jump('unlock')
    a.label('exclusive');a.rr(39,'t2','t1','zero','nor');a.rr(36,'t2','t2','a0','and')
    a.b(4,'t2','zero','unlock');a.li('t0',0x40);a.b(5,'a0','t0','check_armed');a.b(5,'v0','zero','latch');a.label('check_armed');a.load('t0',ARMED,'t3');a.b(4,'t0','zero','unlock')
    a.sw('zero',ARMED,'t3');a.li('t0',0x40);a.b(4,'a0','t0','latch')
    a.b(5,'v0','zero','unlock')
    a.label('latch');a.sw('a0',PENDING,'t3');a.rr(33,'v0','a0','zero','addu');a.jump('unlock')
    entry('consume',True);lock();a.load('v0',PENDING,'t3')
    for off in(ACTIVE,ARMED,PENDING):a.sw('zero',off,'t3')
    a.li('t0',1);a.sw('t0',CONSUMED,'t3');a.jump('unlock')
    entry('reset');lock()
    for off in(ACTIVE,PREV,ARMED,PENDING,CONSUMED):a.sw('zero',off,'t3')
    a.li('v0',1)
    a.label('unlock');a.sw('zero',BUSY,'t3')
    a.label('return')
    for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
    a.add('sp','sp',16);a.jr('ra')
    blob=a.finish();need(base+len(blob)<=0x80800000,'code bound')
    need(base+len(blob)<=state or state+STATE_SIZE<=base,'actual code/state alias')
    return blob,a
