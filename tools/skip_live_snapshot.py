# SPDX-License-Identifier: MIT
"""Narrow source-backed read-only live battle snapshot into owned112B.

This is not final skip/renderer admission. Caller authenticates VM/receipt owner,
scene resource feasibility, coordinates and battle timing; serializes live unit
and record writers, then revalidates the sealed snapshot before bypass/commit.
Unit indices are independently bounded72; linked/unavailable/empty slots and
non-normal result flags reject. HP uses the original gauge HP branch, never EN.
Output MAGIC is cleared first and published last. Failure leaves no valid input.
No original unit, result, VM, HP or commit state is written.
"""
from resident_loader import Asm
from skip_result_plan import MAGIC,ALLOWED
# Shared ALLOWED admits weapon selector0/1 only (bit2000 rejects2/3).
# Copy each original record verbatim, including bit1000; never normalize flags.
UNIT_BASE=0x801e6000;MAP_BASE=0x80100e3c;RESULT=0x800fdd00
BYTES=112

def generate(base,destination):
    if any(type(p)is not int or p&3 or not 0x80200000<=p<p+n<=0x80800000
           for p,n in ((base,4),(destination,BYTES))):raise ValueError('aligned owned highRAM required')
    a=Asm(base);a.li('a0',destination);a.sw('zero',0,'a0');a.sw('zero',4,'a0')
    a.li('t6',0x801028b4);a.load('t0',0,'t6');a.ck('t0',UNIT_BASE,'fail')
    a.li('t6',0x80116188);a.load('t0',0,'t6',1);a.load('t1',1,'t6',1)
    a.b(4,'t0','t1','fail')
    for idx,reg in enumerate(('t0','t1')):
        a.i(11,'t2',reg,72,'sltiu');a.b(4,'t2','zero','fail');a.sw(reg,24+4*idx,'a0')
    for idx in (0,1):
        a.load('t0',24+idx*4,'a0');a.shift(0,'t1','t0',5);a.li('t2',MAP_BASE);a.rr(33,'t1','t1','t2','addu')
        a.load('t2',0,'t1',1);a.li('t3',255);a.b(4,'t2','t3','fail')
        a.load('t2',8,'t1');a.li('t3',0x01800000);a.rr(36,'t2','t2','t3','and');a.b(5,'t2','zero','fail')
        a.load('t2',12,'t1');a.li('t3',0x200000);a.rr(36,'t2','t2','t3','and');a.b(5,'t2','zero','fail')
        # 0x144 = ((id*5)*16 + id)*4, matching original gauge arithmetic.
        a.shift(0,'t1','t0',2);a.rr(33,'t1','t1','t0','addu');a.shift(0,'t1','t1',4)
        a.rr(33,'t1','t1','t0','addu');a.shift(0,'t1','t1',2);a.li('t2',UNIT_BASE);a.rr(33,'t1','t1','t2','addu')
        a.load('t2',0,'t1');a.load('t3',4,'t1');a.li('t4',0x1ffff)
        a.shift(2,'t2','t2',13);a.rr(36,'t2','t2','t4','and')
        a.rr(36,'t5','t3','t4','and');a.shift(2,'t3','t3',17);a.rr(33,'t3','t3','t5','addu')
        a.b(4,'t2','zero','fail');a.rr(43,'t5','t3','t2','sltu');a.b(5,'t5','zero','fail')
        a.rr(43,'t5','t4','t3','sltu');a.b(5,'t5','zero','fail')
        a.sw('t2',8+idx*4,'a0');a.sw('t3',16+idx*4,'a0')
    a.li('t6',RESULT);a.load('t0',0,'t6');a.li('t1',~ALLOWED&0xffffffff)
    a.rr(36,'t2','t0','t1','and');a.b(5,'t2','zero','fail')
    a.i(12,'t2','t0',0x70,'andi');a.ck('t2',0x70,'fail')
    a.li('t2',0x40000);a.rr(36,'t3','t0','t2','and');a.li('t4',1)
    a.b(5,'t3','zero','records')
    a.load('t0',40,'t6');a.rr(36,'t3','t0','t1','and');a.b(5,'t3','zero','fail')
    a.rr(36,'t3','t0','t2','and');a.b(4,'t3','zero','fail')
    a.i(12,'t3','t0',0x70,'andi');a.ck('t3',0x70,'fail');a.li('t4',2)
    a.label('records');a.sw('t4',4,'a0')
    for off in range(0,40,4):a.load('t0',off,'t6');a.sw('t0',32+off,'a0')
    a.li('t0',1);a.b(4,'t4','t0','clear_second')
    for off in range(0,40,4):a.load('t0',40+off,'t6');a.sw('t0',72+off,'a0')
    a.jump('publish');a.label('clear_second')
    for off in range(72,112,4):a.sw('zero',off,'a0')
    a.label('publish');a.li('t0',MAGIC);a.sw('t0',0,'a0');a.li('v0',1);a.jr('ra')
    a.label('fail');a.sw('zero',4,'a0');a.li('v0',0);a.jr('ra')
    blob=a.finish()
    if base+len(blob)>0x80800000 or base<destination+BYTES and destination<base+len(blob):raise ValueError('code/output alias')
    return blob,a
