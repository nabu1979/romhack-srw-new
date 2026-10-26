# SPDX-License-Identifier: MIT
"""Unintegrated native GPU transfer transaction; no real-GPU success claim.

Entry ABI a0=0 begin backup /1 begin restore /2 poll /3 upload owned texture /4 fence-only, a1=nonzero token,
a2=monotonic frame epoch, a3=nonzero caller-validated owner/context cookie.
v0=-1 rejected/uncertain,0 pending,1 completed. Calls native Store/Load transfer primitives directly and DrawSync(1).
Primitive zero means issued, never completed; wrapper enqueue is deliberately bypassed
because it discards a primitive failure return.
Caller owns the RECT/buffer/state/code until a known terminal drain, serializes
GPU producers, verifies real owner identity and zero-initializes fresh
state once (never reset an in-flight transaction). Exact-cookie equality is not
an independent owner proof. The original I_MASK swap brackets each queue/poll/
issue operation and is restored before every return; no mask spans frames.
Terminal uncertain state must retain resources.
"""
from resident_loader import Asm
BACKUP_PENDING, BACKED_UP, RESTORE_PENDING, RESTORED, UNCERTAIN = range(1,6)
UPLOAD_PENDING, UPLOADED = 6, 7
# State words: phase,token,owner,issued_epoch,backup_valid,busy, RECT(8 bytes).
STATE_BYTES=32;BUFFER_BYTES=28800
GUARDS={0x80061298:0x80061258,0x80061260:0x80053ccc,
        0x80061274:0x80053904,0x80061278:0x800536b0,
        0x80061294:0x800543e8,0x80061380:0x1f8010a8,0x80061374:0x1f801814,
        0x80061370:0x1f801810,0x80061378:0x1f8010a0,0x8006137c:0x1f8010a4,
        0x800612a4:0x02000400,0x8005b830:0x1f801074}

def generate(base,state,backup,rect=(2,8,60,240),texture_source=None):
    x,y,w,h=rect
    if (w,h)!=(60,240) or not(0<=x<x+w<=1024 and 0<=y<y+h<=512) or x%64!=2 or y%256!=8:
        raise ValueError('known type0 texture RECT geometry required')
    spans=[]
    for p,n in ((base,4),(state,STATE_BYTES),(backup,BUFFER_BYTES))+(() if texture_source is None else ((texture_source,BUFFER_BYTES),)):
        if type(p)is not int or p&3 or not 0x80200000<=p<p+n<=0x80800000:raise ValueError('owned highRAM bounds')
        if any(p<q+m and q<p+n for q,m in spans):raise ValueError('alias')
        spans.append((p,n))
    a=Asm(base)
    a.add('sp','sp',-40)
    for i,r in enumerate(['s0','s1','s2','s3','s4','s5','s6','s7','ra']):a.sw(r,i*4,'sp')
    a.li('s0',state);a.mov('s1','a0');a.mov('s2','a2');a.mov('s3','a1');a.mov('s4','a3');a.li('s6',0)
    a.load('t0',20,'s0');a.b(5,'t0','zero','reject')
    a.b(4,'s3','zero','reject');a.b(4,'s4','zero','reject')
    a.i(11,'t0','s1',5,'sltiu');a.b(4,'t0','zero','reject')
    for p,v in GUARDS.items():
        a.li('t6',p);a.load('t0',0,'t6');a.ck('t0',v,'reject')
    a.li('t6',0x800612a2);a.load('t0',0,'t6',1);a.b(5,'t0','zero','reject') # exclude native debug callbacks
    a.load('s5',0,'s0')
    a.b(4,'s1','zero','begin')
    a.load('t0',4,'s0');a.b(5,'t0','s3','reject')
    a.load('t0',8,'s0');a.b(5,'t0','s4','reject')
    a.load('t0',24,'s0');a.ck('t0',x|(y<<16),'reject')
    a.load('t0',28,'s0');a.ck('t0',w|(h<<16),'reject')
    a.li('t0',4);a.b(4,'s1','t0','fence')
    a.li('t0',1);a.b(4,'s1','t0','restore')
    a.li('t0',3);a.b(4,'s1','t0','upload')
    a.li('t0',BACKUP_PENDING);a.b(4,'s5','t0','poll')
    a.li('t0',UPLOAD_PENDING);a.b(4,'s5','t0','poll')
    a.ck('s5',RESTORE_PENDING,'reject');a.jump('poll')
    a.label('fence');a.li('t0',RESTORED);a.b(4,'s5','t0','fence_restored')
    a.li('t0',BACKED_UP);a.b(4,'s5','t0','require_backup')
    a.li('t0',UPLOADED);a.b(4,'s5','t0','require_backup');a.jump('reject')
    a.label('fence_restored');a.load('t0',16,'s0');a.b(5,'t0','zero','reject');a.jump('acquire')
    a.label('begin');a.b(5,'s5','zero','reject');a.jump('acquire')
    a.label('restore');a.li('t0',UPLOADED);a.b(4,'s5','t0','require_backup')
    a.ck('s5',BACKED_UP,'reject');a.jump('require_backup')
    a.label('upload')
    if texture_source is None:a.jump('reject')
    else:a.ck('s5',BACKED_UP,'reject')
    a.label('require_backup');a.load('t0',16,'s0');a.ck('t0',1,'reject');a.jump('acquire')
    a.label('poll');a.load('t0',12,'s0');a.rr(43,'t1','t0','s2','sltu');a.b(4,'t1','zero','wait')
    a.label('acquire');a.li('s6',1);a.sw('s6',20,'s0')
    # Same short hardware IRQ-mask swap as native enqueue53D38/53E08.
    # Re-sample queue and GPU only after interrupts are masked. No mask is
    # retained while yielding to the next frame, including uncertain returns.
    a.li('a0',0);a.call(0x8004abac);a.mov('s7','v0')
    # Do not let DrawSync(1) drain a nonempty software queue in this bounded
    # helper. Normal native IRQ/mainloop must advance queued work externally.
    a.li('t6',0x800613a4);a.load('t0',0,'t6');a.load('t1',4,'t6')
    a.i(11,'t2','t0',64,'sltiu');a.b(4,'t2','zero','reject')
    a.i(11,'t2','t1',64,'sltiu');a.b(4,'t2','zero','reject')
    a.b(5,'t0','t1','wait')
    a.li('a0',1);a.call(0x80051f28)
    a.rr(42,'t0','v0','zero','slt');a.b(5,'t0','zero','uncertain')
    a.b(5,'v0','zero','wait')
    a.li('t0',4);a.b(4,'s1','t0','done')
    a.li('t0',2);a.b(4,'s1','t0','complete')
    a.li('t0',3);a.b(4,'s1','t0','issue_upload')
    a.b(5,'s1','zero','issue_restore')
    a.sw('s3',4,'s0');a.sw('s4',8,'s0');a.sw('zero',16,'s0')
    a.li('t0',x|(y<<16));a.sw('t0',24,'s0');a.li('t0',w|(h<<16));a.sw('t0',28,'s0')
    a.li('s5',BACKUP_PENDING);a.sw('s5',0,'s0');a.sw('s2',12,'s0')
    a.add('a0','s0',24);a.li('a1',backup);a.call(0x80053904);a.jump('accepted')
    a.label('issue_restore');a.li('s5',RESTORE_PENDING);a.sw('s5',0,'s0');a.sw('s2',12,'s0')
    a.add('a0','s0',24);a.li('a1',backup);a.call(0x800536b0);a.jump('accepted')
    a.label('issue_upload')
    if texture_source is None:a.jump('reject')
    else:
        a.li('s5',UPLOAD_PENDING);a.sw('s5',0,'s0');a.sw('s2',12,'s0')
        a.add('a0','s0',24);a.li('a1',texture_source);a.call(0x800536b0)
    a.label('accepted');a.rr(42,'t0','v0','zero','slt');a.b(5,'t0','zero','uncertain')
    a.b(5,'v0','zero','uncertain')
    a.load('t0',24,'s0');a.ck('t0',x|(y<<16),'uncertain')
    a.load('t0',28,'s0');a.ck('t0',w|(h<<16),'uncertain');a.jump('wait')
    a.label('complete');a.li('t0',UPLOAD_PENDING);a.b(4,'s5','t0','uploaded')
    a.ck('s5',BACKUP_PENDING,'restored')
    a.li('t0',BACKED_UP);a.sw('t0',0,'s0');a.li('t0',1);a.sw('t0',16,'s0');a.jump('done')
    a.label('restored');a.li('t0',RESTORED);a.sw('t0',0,'s0');a.sw('zero',16,'s0')
    a.jump('done')
    a.label('uploaded');a.li('t0',UPLOADED);a.sw('t0',0,'s0')
    a.label('done');a.li('v0',1);a.jump('out')
    a.label('uncertain');a.li('t0',UNCERTAIN);a.sw('t0',0,'s0')
    a.label('reject');a.li('v0',-1);a.jump('out')
    a.label('wait');a.li('v0',0)
    a.label('out');a.b(4,'s6','zero','unlocked')
    a.sw('v0',36,'sp');a.mov('a0','s7');a.call(0x8004abac)
    a.load('v0',36,'sp');a.sw('zero',20,'s0')
    a.label('unlocked')
    for i,r in enumerate(['s0','s1','s2','s3','s4','s5','s6','s7','ra']):a.load(r,i*4,'sp')
    a.add('sp','sp',40);a.jr('ra')
    blob=a.finish()
    if base+len(blob)>0x80800000 or any(base<p+n and p<base+len(blob)for p,n in spans[1:]):raise ValueError('code overlap')
    return blob,a
