# SPDX-License-Identifier: MIT
"""Unintegrated native result-admission component; no hooks/media publication.

Caller must authenticate the battle/commit owner and snapshot after the dynamic
prelude but BEFORE scene bypass. It must prove valid live unit indices and
resolved recipient non-aliasing; byte-width checks below are not unit validity.
Input112B and output40B must be aligned, owned and non-overlapping. Revalidate
the sealed snapshot before display/commit; failure after bypass is NOT native
animation fallback. This routine only classifies the narrow source-proven normal mode0
subset and writes a private output plan. It never changes original units/results.
Unsupported classes fall back BEFORE any presentation lease. Ownership, render,
miss text, resource feasibility and original commit are separate unimplemented
integration gates; success here is not permission to bypass animation alone.
"""
from resident_loader import Asm

ENTRY=0x80240000  # component test/link location, not published RAM ownership
MAGIC=0x4E525031
# Input: magic,count,hp0,hp1,max0,max1,id0,id1; then original40B records.
# Output: valid,count; then two {recipient,beforeHP,damage,kind}16B events.
# Kind1=normal successful zero/nonzero,2=not successful,3=lethal.
ALLOWED=0x241C70 # weapon selector0/1; bit2000 excluded so selectors2/3 reject
# Native41984..419B8 copies selected weapon-slot+26 low2 into bits13:12.
# Original3D00 consumers4200C/42328 and kill42568 distinguish only selector2.
# Keep selector1 intact in snapshots/results; this mask does not permit2/3.
# Effect selector mask70 is separate; exact sentinel7 checked below.
# Field6:4 must be7: native helper return0 / no selected effect.
# Fields0..6 are NOT inferred safe from old synthetic zero-filled fixtures.
# Bit21 is preserved in the input: native producer408C4 and postcalculate41A34
# retain it; visual consumerEAFAC uses it. The HP plan does not reinterpret it.

def reference(snapshot):
    count,hps,maxima,ids,records=snapshot
    if count not in (1,2) or len(records)<count:return None
    if ids[0]==ids[1] or any(not 0<=u<256 for u in ids):return None
    if any(not 0<h<=mx<=0x1ffff for h,mx in zip(hps,maxima)):return None
    out=[]
    for i in range(count):
        flags,damage=records[i]
        if flags&~ALLOWED or flags&0x70!=0x70 or bool(flags&0x40000)!=(i==count-1):return None
        recipient=1-i;before=hps[recipient]
        if not 0<=damage<=before:return None
        accepted=bool(flags&0x800);lethal=bool(flags&0x400)
        if not accepted:
            if damage or lethal:return None
            kind=2
        elif lethal:
            if damage!=before or i!=count-1:return None
            kind=3
        else:
            if damage==before:return None
            kind=1
        out.append((ids[recipient],before,damage,kind))
    return out

def generate(*, base=ENTRY):
    if type(base)is not int or base&3 or not 0x80200000<=base<0x80800000-1024:
        raise ValueError("explicit aligned code ownership")
    a=Asm(base)
    # Leaf routine: only caller-saved registers; no stack/native state writes.
    a.sw('zero',0,'a1');a.sw('zero',4,'a1')
    a.load('t0',0,'a0');a.li('t1',MAGIC);a.b(5,'t0','t1','fail')
    a.load('t0',4,'a0');a.add('t1','t0',-1);a.i(11,'t2','t1',2,'sltiu');a.b(4,'t2','zero','fail')
    a.load('t1',24,'a0');a.load('t2',28,'a0');a.b(4,'t1','t2','fail')
    for off in (24,28):
        a.load('t1',off,'a0');a.i(11,'t2','t1',256,'sltiu');a.b(4,'t2','zero','fail')
    for hp,mx in ((8,16),(12,20)):
        a.load('t1',hp,'a0');a.b(4,'t1','zero','fail');a.load('t2',mx,'a0')
        a.rr(43,'t3','t2','t1','sltu');a.b(5,'t3','zero','fail')
        a.li('t3',0x20000);a.rr(43,'t3','t2','t3','sltu');a.b(4,'t3','zero','fail')
    for i in (0,1):
        if i:
            a.load('t0',4,'a0');a.li('t1',1);a.b(4,'t0','t1','success')
        a.load('t1',32+40*i,'a0')
        a.li('t2',~ALLOWED&0xffffffff);a.rr(36,'t2','t1','t2','and');a.b(5,'t2','zero','fail')
        a.i(12,'t2','t1',0x70,'andi');a.ck('t2',0x70,'fail')
        a.li('t2',0x40000);a.rr(36,'t2','t1','t2','and')
        if i==0:
            a.load('t0',4,'a0');a.li('t3',1);a.b(4,'t0','t3','one_terminal')
            a.b(5,'t2','zero','fail');a.jump('terminal_ok0')
            a.label('one_terminal');a.b(4,'t2','zero','fail');a.label('terminal_ok0')
        else:a.b(4,'t2','zero','fail')
        a.load('t3',40+40*i,'a0') # damage +8
        a.load('t4',12-4*i,'a0')
        a.rr(43,'t2','t4','t3','sltu');a.b(5,'t2','zero','fail')
        a.i(12,'t2','t1',0x800,'andi');a.b(5,'t2','zero',f'accepted{i}')
        a.b(5,'t3','zero','fail');a.i(12,'t2','t1',0x400,'andi');a.b(5,'t2','zero','fail')
        a.li('t5',2);a.jump(f'emit{i}')
        a.label(f'accepted{i}');a.i(12,'t2','t1',0x400,'andi');a.b(5,'t2','zero',f'lethal{i}')
        a.b(4,'t3','t4','fail');a.li('t5',1);a.jump(f'emit{i}')
        a.label(f'lethal{i}');a.b(5,'t3','t4','fail')
        a.i(12,'t2','t1',0x70,'andi');a.ck('t2',0x70,'fail')
        a.li('t2',0x40000);a.rr(36,'t2','t1','t2','and');a.b(4,'t2','zero','fail')
        a.li('t5',3)
        a.label(f'emit{i}');a.load('t2',28-4*i,'a0')
        for r,off in [('t2',8),('t4',12),('t3',16),('t5',20)]:a.sw(r,off+16*i,'a1')
    a.label('success');a.load('t0',4,'a0');a.sw('t0',4,'a1');a.li('v0',1);a.sw('v0',0,'a1');a.jr('ra')
    a.label('fail');a.li('v0',0);a.jr('ra')
    return a.finish(),a
