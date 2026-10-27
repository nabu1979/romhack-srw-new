# SPDX-License-Identifier: MIT
"""UNLINKED known MAP-asset pristine cache; no CD, hook or media changes.

Caller owns/serializes assets before any presentation admission, supplies three
lifetime fields, and cold-zeros CACHE_SIZE. Original preflight/CRC entries must
be the exact compatible generated map_asset_preflight, with the supplied data
addresses. No reentrant decoder use. CRC detects accidental corruption only.
The separate pristine copy is never given to MISS/native presentation writers.
A warm destination CRC validates the copied cache; no duplicate cache CRC pass.
reset invalidates VALID only (never BUSY); caller then advances generation.
Context drift never publishes cache validity; original preflight return is not
fabricated. Caller must still validate admission ownership after this helper.
"""
from resident_loader import Asm,need
from map_asset_preflight import SOURCE,PREFIX,PREFIX_CRC,GROUPS,DECODED_BYTES,GLOBALS
CACHE_SIZE=32
VALID,BUSY,ROOT,GEN,EPOCH=0,4,8,12,16
SAVED=['at','v1','a0','a1','a2','a3']+[f't{i}'for i in range(10)]+['ra']
FRAME=96

def generate(base,preflight_entry,crc_entry,*,state,packed,decoded,cache_state,
             cache_data,root_field,gen_field,map_epoch_field):
    spans=[(state,32),(packed,0x5000),(decoded,DECODED_BYTES),
           (cache_state,CACHE_SIZE),(cache_data,DECODED_BYTES)]
    for p,n in spans:
        need(type(p)is int and p%4==0 and 0x80200000<=p<p+n<=0x80800000,'owned aligned data')
    for i,(p,n)in enumerate(spans):
        need(all(not(p<q+m and q<p+n)for q,m in spans[i+1:]),'data alias')
    for p in(base,preflight_entry,crc_entry):
        need(type(p)is int and p%4==0 and 0x80200000<=p<0x80800000,'owned code')
        need(all(not q<=p<q+n for q,n in spans),'code/data alias')
    fields=(root_field,gen_field,map_epoch_field)
    for p in fields:
        need(type(p)is int and p%4==0 and 0x80000000<=p<0x80800000,'lifetime field')
        need(all(not(q<=p<q+n)for q,n in spans),'field/data alias')
    need(len(set(fields))==3,'distinct lifetime fields')
    a=Asm(base)
    def read(p,r='t0'):a.li('t7',p);a.load(r,0,'t7')
    def write(p,r):a.li('t7',p);a.sw(r,0,'t7')
    def copy(src,dst,n,label):
        blocks,tail=divmod(n,32);a.li('t0',src);a.li('t1',dst)
        regs=['t3','t4','t5','t6','t7','t8','t9','a2']
        if blocks:
            a.li('t2',blocks);a.label(label)
            for i,r in enumerate(regs):a.i(35,r,'t0',i*4,'lw')
            for i,r in enumerate(regs):a.sw(r,i*4,'t1')
            a.add('t0','t0',32);a.add('t1','t1',32);a.add('t2','t2',-1);a.b(5,'t2','zero',label)
        for i in range(tail):
            a.load('t3',i,'t0',1);a.i(40,'t3','t1',i,'sb')
    def crc(p,n,v):
        a.li('a0',p);a.li('a1',n);a.call(crc_entry);a.ck('v0',v,'warm_fail')
    def context(fail):
        for i,p in enumerate(fields):
            read(p);a.load('t1',72+i*4,'sp');a.b(5,'t0','t1',fail)
    a.label('reset');a.add('sp','sp',-8);a.sw('t7',0,'sp')
    write(cache_state+VALID,'zero');a.load('t7',0,'sp');a.add('sp','sp',8);a.jr('ra')
    a.label('entry');a.add('sp','sp',-FRAME)
    for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
    read(cache_state+BUSY);a.b(5,'t0','zero','no')
    read(state+4);a.b(5,'t0','zero','no')
    a.li('t0',1);write(cache_state+BUSY,'t0')
    for i,p in enumerate(fields):read(p);a.sw('t0',72+i*4,'sp')
    a.ck('a0',SOURCE,'cold');a.li('t0',PREFIX);a.rr(43,'t0','a1','t0','sltu');a.b(5,'t0','zero','cold')
    a.load('t0',80,'sp');a.b(4,'t0','zero','cold');a.li('t1',-1);a.b(4,'t0','t1','cold')
    read(cache_state+VALID);a.ck('t0',1,'cold')
    for i,off in enumerate((ROOT,GEN,EPOCH)):
        read(cache_state+off);a.load('t1',72+i*4,'sp');a.b(5,'t0','t1','cold')
    write(state,'zero');a.li('t0',1);write(state+4,'t0')
    # Match native preflight's saved return slot; restore entry RA on exit.
    a.load('t0',64,'sp');write(state+8,'t0')
    for i in range(5):read(GLOBALS+i*4);write(state+12+i*4,'t0')
    copy(SOURCE,packed,PREFIX,'packed_copy');crc(packed,PREFIX,PREFIX_CRC)
    copy(cache_data,decoded,DECODED_BYTES,'hit_copy')
    dst=decoded
    for _,_,_,n,c in GROUPS:crc(dst,n,c);dst+=n
    context('warm_fail')
    write(state+4,'zero');a.li('t0',1);write(state,'t0');a.li('v0',1);a.jump('done')
    a.label('warm_fail');write(state+4,'zero')
    a.label('cold');write(cache_state+VALID,'zero')
    a.load('a0',8,'sp');a.load('a1',12,'sp');a.call(preflight_entry)
    a.sw('v0',84,'sp');a.ck('v0',1,'cold_return')
    context('cold_return');a.load('t0',80,'sp');a.b(4,'t0','zero','cold_return')
    a.li('t1',-1);a.b(4,'t0','t1','cold_return')
    copy(decoded,cache_data,DECODED_BYTES,'fill_copy')
    context('cold_return')
    for i,off in enumerate((ROOT,GEN,EPOCH)):
        a.load('t0',72+i*4,'sp');write(cache_state+off,'t0')
    a.li('t0',1);write(cache_state+VALID,'t0')
    a.label('cold_return');a.load('v0',84,'sp')
    a.label('done');write(cache_state+BUSY,'zero');a.jump('return')
    a.label('no');a.li('v0',0)
    a.label('return')
    for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
    a.add('sp','sp',FRAME);a.jr('ra')
    blob=a.finish();end=base+len(blob)
    need(end<=0x80800000,'code limit')
    need(all(not(base<q+n and q<end)for q,n in spans),'code/data alias')
    need(all(not base<=p<end for p in (*fields,preflight_entry,crc_entry)),'code alias')
    return blob,a
