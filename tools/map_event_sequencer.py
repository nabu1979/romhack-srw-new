# SPDX-License-Identifier: MIT
"""Unintegrated presentation-only sequencer; no unit/result commit or GPU lease.

Plan40B: valid,count,2x{recipient,beforeHP,damage,kind}. Seal32B:
valid,token,generation,id0,id1,hp0,hp1,unitbase. Caller owns immutable masterseal
and exact resolved-record provenance; this component checks seal against live
native participants/HP and private plan copy, not result-calculation semantics.
Callbacks: task_start/poll use map_task_driver ABI; fence is DrawSync(1)-style
(0idle,positivepending,negativefault). Every task transition requires native
retirement AND caller GPU fence. DONE is one-shot until explicit init. Caller may init only at cold start or
after the previous battle has completely returned all leases; never while active.
"""
from resident_loader import Asm
PHASE,TOKEN,GEN,INDEX,STAGE,SAVED_RA=0,4,8,12,16,20
RETIRE_FRAME=24
PLAN,SEAL,SIZE=64,112,160

def generate(task_start,task_poll,fence,*,base=0x80600000,state=0x80602000,
             plan=0x80603000,seal=0x80603100,end=0x80604000,submission_barrier=False,frame_address=0x800FE024):
    if any(x&3 or not 0x80200000<=x<0x80800000 for x in (task_start,task_poll,fence,base,state,plan,seal,end)):raise ValueError('aligned highRAM contract')
    spans=((state,state+SIZE),(plan,plan+40),(seal,seal+32))
    if any(lo>=hi or hi>end for lo,hi in spans) or any(a<d and b>c for i,(a,b)in enumerate(spans)for c,d in spans[i+1:]):raise ValueError('owner overlap/capacity')
    a=Asm(base)
    def read(addr,r='t0'):
        a.li('t6',addr);a.load(r,0,'t6')
    def write(addr,r):
        a.li('t6',addr);a.sw(r,0,'t6')
    def check(addr,value,fail):read(addr);a.ck('t0',value,fail)
    def copy(src,dst,n):
        for off in range(0,n,4):read(src+off);write(dst+off,'t0')
    def save_ra():write(state+SAVED_RA,'ra')
    def ret(value):a.li('v0',value);a.jump('return_saved')
    a.label('init');a.li('t6',state)
    for off in range(0,SIZE,4):a.sw('zero',off,'t6')
    a.li('v0',1);a.jr('ra')
    a.label('start');check(state+PHASE,0,'reject_direct')
    a.b(4,'a0','zero','reject_direct');a.b(4,'a1','zero','reject_direct');save_ra()
    write(state+TOKEN,'a0');write(state+GEN,'a1')
    copy(plan,state+PLAN,40);copy(seal,state+SEAL,32)
    a.call('validate');a.b(4,'v0','zero','reject_saved')
    write(state+INDEX,'zero');write(state+STAGE,'zero');a.li('t0',1);write(state+PHASE,'t0')
    a.jump('launch')
    a.label('step');check(state+PHASE,1,'reject_direct')
    read(state+TOKEN);a.b(5,'t0','a0','reject_direct');read(state+GEN);a.b(5,'t0','a1','reject_direct');save_ra()
    a.call('validate');a.b(4,'v0','zero','fault')
    read(state+STAGE);a.i(12,'t0','t0',1,'andi');a.b(5,'t0','zero','fence')
    read(state+TOKEN,'a0');a.call(task_poll)
    a.li('t0',1);a.b(4,'v0','t0','pending');a.li('t0',2);a.b(5,'v0','t0','fault')
    read(state+STAGE);a.add('t0','t0',1);write(state+STAGE,'t0')
    if submission_barrier:
        read(frame_address);write(state+RETIRE_FRAME,'t0');a.jump('pending')
    a.label('fence')
    if submission_barrier:
        read(state+RETIRE_FRAME,'t4');read(frame_address);a.rr(43,'t1','t0','t4','sltu');a.b(5,'t1','zero','fault');a.b(4,'t0','t4','pending')
    a.li('a0',1);a.call(fence);a.negative('v0','fault');a.b(5,'v0','zero','pending')
    read(state+STAGE);a.li('t1',1);a.b(5,'t0','t1','event_done')
    a.li('t0',2);write(state+STAGE,'t0');a.jump('launch')
    a.label('event_done');read(state+INDEX);a.add('t0','t0',1);write(state+INDEX,'t0')
    read(state+PLAN+4,'t1');a.b(4,'t0','t1','done');write(state+STAGE,'zero')
    a.label('launch')
    # Revalidate immediately before each task, including after external fence.
    a.call('validate');a.b(4,'v0','zero','fault')
    read(state+INDEX,'t0');a.shift(0,'t0','t0',4);a.li('t1',state+PLAN+8);a.rr(33,'t5','t0','t1','addu')
    a.load('a2',0,'t5');a.load('t2',8,'t5');a.rr(35,'a3','zero','t2','subu')
    a.load('t3',12,'t5');read(state+STAGE,'t0');a.b(5,'t0','zero','gauge_kind')
    a.li('a1',0);a.li('t0',2);a.b(5,'t3','t0','call_start');a.li('a1',3);a.jump('call_start')
    a.label('gauge_kind');a.li('a1',1);a.b(5,'t2','zero','call_start');a.li('a1',2)
    a.label('call_start');read(state+TOKEN,'a0');a.call(task_start);a.li('t0',1);a.b(5,'v0','t0','fault')
    a.label('pending');ret(1)
    a.label('done');a.li('t0',2);write(state+PHASE,'t0');ret(2)
    a.label('fault');a.li('t0',3);write(state+PHASE,'t0')
    a.label('reject_saved');ret(0)
    a.label('return_saved');read(state+SAVED_RA,'ra');a.jr('ra')
    a.label('reject_direct');a.li('v0',0);a.jr('ra')
    a.label('validate')
    check(state+SEAL,1,'invalid');check(state+PLAN,1,'invalid')
    for off in range(0,32,4):read(state+SEAL+off,'t4');read(seal+off);a.b(5,'t0','t4','invalid')
    for off,copyoff in ((TOKEN,4),(GEN,8)):
        read(state+off,'t4');read(state+SEAL+copyoff);a.b(5,'t0','t4','invalid')
    read(state+PLAN+4,'t0');a.add('t0','t0',-1);a.i(11,'t0','t0',2,'sltiu');a.b(4,'t0','zero','invalid')
    read(state+SEAL+28,'t5');read(0x801028B4);a.b(5,'t0','t5','invalid')
    a.i(12,'t0','t5',3,'andi');a.b(5,'t0','zero','invalid')
    a.li('t0',0x80030000);a.rr(43,'t0','t5','t0','sltu');a.b(5,'t0','zero','invalid')
    a.li('t0',0x80200000-72*0x144);a.rr(43,'t0','t0','t5','sltu');a.b(5,'t0','zero','invalid')
    read(state+SEAL+12,'t3');read(state+SEAL+16);a.b(4,'t0','t3','invalid')
    for i in (0,1):
        read(state+SEAL+12+i*4,'t3');a.i(11,'t0','t3',72,'sltiu');a.b(4,'t0','zero','invalid')
        a.li('t6',0x80116188+i);a.load('t0',0,'t6',1);a.b(5,'t0','t3','invalid')
        # native unit stride324 = (id*5*16 + id)*4
        a.shift(0,'t0','t3',2);a.rr(33,'t0','t0','t3','addu');a.shift(0,'t0','t0',4);a.rr(33,'t0','t0','t3','addu');a.shift(0,'t0','t0',2)
        a.rr(33,'t2','t5','t0','addu');a.load('t0',0,'t2');a.shift(2,'t0','t0',13);a.li('t1',0x1ffff);a.rr(36,'t0','t0','t1','and')
        read(state+SEAL+20+i*4,'t4');a.b(4,'t4','zero','invalid');a.b(5,'t0','t4','invalid')
        a.load('t0',4,'t2');a.rr(36,'t1','t0','t1','and');a.shift(2,'t0','t0',17);a.rr(33,'t0','t0','t1','addu')
        a.rr(43,'t1','t0','t4','sltu');a.b(5,'t1','zero','invalid')
        a.li('t1',0x20000);a.rr(43,'t0','t0','t1','sltu');a.b(4,'t0','zero','invalid')
    for i in (0,1):
        if i:
            read(state+PLAN+4);a.li('t1',1);a.b(4,'t0','t1','valid')
        off=state+PLAN+8+i*16
        read(state+SEAL+16-i*4,'t4');read(off);a.b(5,'t0','t4','invalid')
        read(state+SEAL+24-i*4,'t4');read(off+4);a.b(5,'t0','t4','invalid')
        read(off+8,'t2');a.rr(43,'t0','t4','t2','sltu');a.b(5,'t0','zero','invalid')
        read(off+12,'t3');a.li('t0',1);a.b(4,'t3','t0','hit'+str(i));a.li('t0',2);a.b(4,'t3','t0','miss'+str(i));a.li('t0',3);a.b(5,'t3','t0','invalid')
        a.b(5,'t2','t4','invalid');check(state+PLAN+4,i+1,'invalid');a.jump('eventok'+str(i))
        a.label('hit'+str(i));a.b(4,'t2','t4','invalid');a.jump('eventok'+str(i))
        a.label('miss'+str(i));a.b(5,'t2','zero','invalid')
        a.label('eventok'+str(i))
    a.label('valid');a.li('v0',1);a.jr('ra')
    a.label('invalid');a.li('v0',0);a.jr('ra')
    blob=a.finish()
    code_end=base+len(blob)
    if code_end>end or any(base<hi and code_end>lo for lo,hi in spans):raise ValueError('code overlap/capacity')
    return blob,a,dict(base=base,state=state,plan=plan,seal=seal,end=end)
