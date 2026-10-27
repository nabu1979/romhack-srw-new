# SPDX-License-Identifier: MIT
"""Unintegrated fixed BOM0_0 raw cache. Native SDK safety remains a callback.

acquire() returns1 holding IRQ/ownership, or0 unchanged and unlocked.
release() always restores IRQ, returns1 if still valid, else0. Neither may
reenter this cache. CRC runs outside the critical interval. Native read is never
called while locked. Caller cold-zeros state; reset changes VALID only.
Raw payload is18 sectors; remaining staging bytes are never cached/modified.
"""
from resident_loader import Asm, need
NATIVE=0x80032A18
ISSUER=0x8014F098
PARENT=0x8014D794
DEST=0x801B0000
FILE=0x25
SIZE=18*2048
CRC=0x8A5BE313
DIRECTORY=0x80078424
DIR_WORDS=(0x425106,0x8bb1,0x304d4f42,0x442e305f,0x313b5441,0)
VALID,BUSY,KEY=0,4,8
STATE_SIZE=32
SAVED=['at','v1','a0','a1','a2','a3']+[f't{i}' for i in range(10)]+['ra']
FRAME=160
SAVE=16
SNAP=96
RESULT=112
RET1=116
FIELDS=(0x8007253C,0x8021000C,0x80211A0C,0x8005B938)

def generate(base,crc_entry,acquire_entry,release_entry,*,state,payload,fields=FIELDS,directory=DIRECTORY,directory_words=DIR_WORDS):
    for p,n in ((state,STATE_SIZE),(payload,SIZE)):
        need(type(p)is int and p%4==0 and 0x80200000<=p<p+n<=0x80800000,'owned data bounds')
    need(state+STATE_SIZE<=payload or payload+SIZE<=state,'state/payload alias')
    need(len(fields)==4 and len(set(fields))==4 and len(directory_words)==6,'exact identity fields')
    for p in (base,crc_entry,acquire_entry,release_entry):
        need(type(p)is int and p%4==0 and 0x80200000<=p<0x80800000,'owned code')
    for p in (*fields,directory):need(type(p)is int and p%4==0 and 0x80000000<=p<0x80800000,'identity pointer')
    a=Asm(base)
    def read(p,r='t0'):a.li('t9',p);a.load(r,0,'t9')
    def write(p,r):a.li('t9',p);a.sw(r,0,'t9')
    def restore():
        for i,r in enumerate(SAVED):a.load(r,SAVE+i*4,'sp')
        a.add('sp','sp',FRAME)
    def context(fail):
        for i,p in enumerate(fields):read(p);a.load('t1',SNAP+i*4,'sp');a.b(5,'t0','t1',fail)
        for i,v in enumerate(directory_words):read(directory+4*i);a.ck('t0',v,fail)
    def copy(src,dst,label):
        a.li('t0',src);a.li('t1',dst);a.li('t2',SIZE//32);a.label(label)
        regs=['t3','t4','t5','t6','t7','t8','t9','a2']
        for i,r in enumerate(regs):a.i(35,r,'t0',i*4,'lw')
        for i,r in enumerate(regs):a.sw(r,i*4,'t1')
        a.add('t0','t0',32);a.add('t1','t1',32);a.add('t2','t2',-1);a.b(5,'t2','zero',label)
    def crc(p,fail):a.li('a0',p);a.li('a1',SIZE);a.call(crc_entry);a.ck('v0',CRC,fail)
    a.label('reset');a.add('sp','sp',-8);a.sw('t9',0,'sp');write(state+VALID,'zero');a.load('t9',0,'sp');a.add('sp','sp',8);a.jr('ra')
    a.label('entry');a.add('sp','sp',-FRAME)
    for i,r in enumerate(SAVED):a.sw(r,SAVE+i*4,'sp')
    a.ck('ra',ISSUER,'native_tail');a.ck('a0',FILE,'native_tail');a.ck('a1',DEST,'native_tail')
    a.load('t0',FRAME+0x10,'sp');a.ck('t0',PARENT,'native_tail')
    read(state+BUSY);a.b(5,'t0','zero','native_tail')
    for i,v in enumerate(directory_words):read(directory+4*i);a.ck('t0',v,'native_tail')
    for i,p in enumerate(fields):read(p);a.sw('t0',SNAP+i*4,'sp')
    # VM root is an aligned pointer in original low2MiB; no exact caller/root
    # value is required. Saturated/uninitialized lifetime keys cannot hit/fill.
    a.load('t0',SNAP,'sp');a.i(12,'t1','t0',3,'andi');a.b(5,'t1','zero','native_tail')
    a.li('t1',0x80000000);a.rr(43,'t2','t0','t1','sltu');a.b(5,'t2','zero','native_tail')
    a.li('t1',0x80200000);a.rr(43,'t2','t0','t1','sltu');a.b(4,'t2','zero','native_tail')
    for off in (4,8):
        a.load('t0',SNAP+off,'sp');a.b(4,'t0','zero','native_tail');a.li('t1',-1);a.b(4,'t0','t1','native_tail')
    a.load('t0',SNAP+12,'sp');a.li('t1',-1);a.b(4,'t0','t1','native_tail')
    a.li('t0',1);write(state+BUSY,'t0')
    read(state+VALID);a.ck('t0',1,'cold')
    for i in range(4):read(state+KEY+i*4);a.load('t1',SNAP+i*4,'sp');a.b(5,'t0','t1','cold')
    crc(payload,'cold');a.call(acquire_entry);a.ck('v0',1,'cold')
    context('hit_unlock_fail');read(state+VALID);a.ck('t0',1,'hit_unlock_fail')
    copy(payload,DEST,'hit_copy');a.call(release_entry);a.ck('v0',1,'cold')
    a.li('v0',DEST);a.jump('done')
    a.label('hit_unlock_fail');a.call(release_entry)
    a.label('cold');write(state+VALID,'zero')
    for r in ('a0','a1','a2','a3'):a.load(r,SAVE+SAVED.index(r)*4,'sp')
    a.call(NATIVE);a.sw('v0',RESULT,'sp');a.sw('v1',RET1,'sp');a.ck('v0',DEST,'cold_return')
    context('cold_return');crc(DEST,'cold_return')
    a.call(acquire_entry);a.ck('v0',1,'cold_return');context('fill_unlock_fail')
    copy(DEST,payload,'fill_copy');a.call(release_entry);a.ck('v0',1,'cold_return')
    crc(payload,'cold_return');context('cold_return')
    a.call(acquire_entry);a.ck('v0',1,'cold_return');context('fill_unlock_fail')
    for i in range(4):a.load('t0',SNAP+i*4,'sp');write(state+KEY+i*4,'t0')
    a.li('t0',1);write(state+VALID,'t0');a.call(release_entry);a.ck('v0',1,'fill_release_fail');a.jump('cold_return')
    a.label('fill_unlock_fail');a.call(release_entry)
    a.label('fill_release_fail');write(state+VALID,'zero')
    a.label('cold_return');a.load('v0',RESULT,'sp');a.load('t0',RET1,'sp');a.sw('t0',SAVE+SAVED.index('v1')*4,'sp')
    a.label('done');write(state+BUSY,'zero');restore();a.jr('ra')
    a.label('native_tail');restore();a.jump(NATIVE)
    blob=a.finish();end=base+len(blob)
    need(end<=0x80800000,'code end')
    data=[(state,state+STATE_SIZE),(payload,payload+SIZE)]
    for lo,hi in data:
        need(not(base<hi and lo<end),'code/data alias')
        need(all(not lo<=p<hi for p in (*fields,directory,crc_entry,acquire_entry,release_entry)),'input/callback data alias')
    need(all(not base<=p<end for p in (*fields,directory,crc_entry,acquire_entry,release_entry)),'code alias')
    return blob,a
