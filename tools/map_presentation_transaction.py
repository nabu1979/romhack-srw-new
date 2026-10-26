# SPDX-License-Identifier: MIT
"""Unintegrated GPU+CPU lease transaction, not battle/VM/commit ownership.

Caller supplies real native-frame epochs and allows the validated palette/frame
callbacks between calls. Frame separation is not proof of callback execution by
itself. All owned tasks must naturally retire before restore. No commit, VM IP,
original HP or result changes. Errors after mutation retain owners in FAULT.
"""
from resident_loader import Asm
IDLE,BACKUP,SETUP,UPLOAD,ACQUIRE_WAIT,ACQUIRED,RESTORE_FENCE,PALETTE_WAIT,RESTORE_GPU,RESTORE_CPU,DONE,CLEAN_RETIRE,CLEAN_DONE=range(13)
FAULT=15;STATE_BYTES=64

def generate(base,state,gpu_state,lease_state,entries):
    if set(entries)!={'gpu','setup','palette_only','restore'}:raise ValueError('real component entries required')
    for p in (base,state,gpu_state,lease_state,*entries.values()):
        if type(p)is not int or p&3 or not 0x80200000<=p<0x80800000:raise ValueError('aligned highRAM binding')
    spans=[(state,state+64),(gpu_state,gpu_state+32),(lease_state,lease_state+776)]
    if any(e>0x80800000 for _,e in spans)or any(x<q and y>p for i,(x,y)in enumerate(spans)for p,q in spans[i+1:]):raise ValueError('state alias')
    a=Asm(base);a.add('sp','sp',-32)
    regs=['ra','s0','s1','s2','s3','s4','s5']
    for i,r in enumerate(regs):a.sw(r,4*i,'sp')
    a.sw('zero',28,'sp')
    a.li('s0',state);a.mov('s1','a0');a.mov('s2','a1');a.mov('s3','a2');a.mov('s4','a3')
    def read(p,r='t0'):a.li('t6',p);a.load(r,0,'t6')
    def check(p,v,label='fault'):read(p);a.ck('t0',v,label)
    def setphase(p):a.li('t0',p);a.sw('t0',0,'s0')
    def gpu(op):
        a.li('a0',op);a.mov('a1','s2');a.mov('a2','s4');a.mov('a3','s3');a.call(entries['gpu'])
    def lease(name):a.mov('a0','s2');a.call(entries[name])
    def pending_result():
        a.b(4,'v0','zero','pending');a.ck('v0',1,'fault')
    def later(nextphase):setphase(nextphase);a.jump('pending')
    a.b(4,'s2','zero','reject');a.b(4,'s3','zero','reject')
    a.i(11,'t0','s1',2,'sltiu');a.b(4,'t0','zero','reject')
    a.load('t0',20,'s0');a.b(5,'t0','zero','pending')
    a.load('s5',0,'s0');a.b(4,'s5','zero','fresh')
    a.li('t0',DONE);a.b(4,'s5','t0','terminal')
    a.li('t0',CLEAN_DONE);a.b(4,'s5','t0','terminal')
    a.load('t0',4,'s0');a.b(5,'t0','s2','reject');a.load('t0',8,'s0');a.b(5,'t0','s3','reject')
    a.li('t0',FAULT);a.b(4,'s5','t0','reject')
    a.li('t0',ACQUIRED);a.b(4,'s5','t0','acquired')
    a.i(11,'t0','s5',5,'sltiu');a.b(5,'t0','zero','require_acquire')
    a.li('t0',CLEAN_RETIRE);a.b(4,'s5','t0','require_acquire')
    a.li('t0',1);a.b(5,'s1','t0','reject');a.jump('frame')
    a.label('require_acquire');a.b(5,'s1','zero','reject');a.jump('frame')
    a.label('acquired');a.b(4,'s1','zero','success');setphase(RESTORE_FENCE);a.li('s5',RESTORE_FENCE);a.jump('frame')
    a.label('terminal')
    a.load('t0',4,'s0');a.b(5,'t0','s2','new_owner');a.load('t0',8,'s0');a.b(5,'t0','s3','new_owner')
    a.li('t0',CLEAN_DONE);a.b(4,'s5','t0','clean_reject');a.b(5,'s1','zero','success');a.jump('reject')
    a.label('new_owner');a.b(5,'s1','zero','reject')
    a.li('t0',CLEAN_DONE);a.b(4,'s5','t0','new_clean_owner');check(gpu_state,4,'reject');a.jump('new_gpu_safe')
    a.label('new_clean_owner');check(gpu_state,0,'reject')
    a.label('new_gpu_safe');check(lease_state,0,'reject');check(lease_state+4,0,'reject')
    a.li('t6',gpu_state)
    for off in range(0,32,4):a.sw('zero',off,'t6')
    a.jump('fresh')
    a.label('fresh');a.b(5,'s1','zero','clean_reject');check(gpu_state,0,'reject');check(lease_state,0,'reject')
    a.sw('s2',4,'s0');a.sw('s3',8,'s0');setphase(BACKUP);a.li('s5',BACKUP);a.jump('execute')
    a.label('frame');a.load('t0',12,'s0');a.rr(43,'t1','t0','s4','sltu');a.b(4,'t1','zero','pending')
    a.label('execute');a.sw('s4',12,'s0');a.li('t0',1);a.sw('t0',20,'s0');a.sw('t0',28,'sp')
    for phase,label in [(BACKUP,'backup'),(SETUP,'setup'),(UPLOAD,'upload'),(ACQUIRE_WAIT,'acquire_wait'),(RESTORE_FENCE,'restore_fence'),(PALETTE_WAIT,'palette_wait'),(RESTORE_GPU,'restore_gpu'),(RESTORE_CPU,'restore_cpu'),(CLEAN_RETIRE,'clean_gpu')]:
        a.li('t0',phase);a.b(4,'s5','t0',label)
    a.jump('fault')
    a.label('backup');read(gpu_state);a.b(4,'t0','zero','backup_begin');a.ck('t0',1,'fault');gpu(2);a.jump('backup_result')
    a.label('backup_begin');gpu(0)
    a.label('backup_result');pending_result();check(gpu_state,2);later(SETUP)
    a.label('setup');a.mov('a0','s2');a.li('a1',0x80069504);a.li('a2',0x80065504);a.li('a3',11);a.call(entries['setup'])
    a.li('t0',1);a.b(4,'v0','t0','setup_ok');a.b(5,'v0','zero','fault')
    check(lease_state,0);check(lease_state+4,0);later(CLEAN_RETIRE)
    a.label('setup_ok');check(lease_state,1);later(UPLOAD)
    a.label('upload');read(gpu_state);a.li('t1',2);a.b(4,'t0','t1','upload_begin');a.ck('t0',6,'fault');gpu(2);a.jump('upload_result')
    a.label('upload_begin');gpu(3)
    a.label('upload_result');pending_result();check(gpu_state,7);a.sw('s4',16,'s0');later(ACQUIRE_WAIT)
    a.label('acquire_wait');gpu(4);pending_result();setphase(ACQUIRED);a.jump('success')
    a.label('restore_fence');gpu(4);pending_result();lease('palette_only');a.ck('v0',1,'fault');a.sw('s4',16,'s0');later(PALETTE_WAIT)
    a.label('palette_wait');gpu(4);pending_result();later(RESTORE_GPU)
    a.label('restore_gpu');a.jump('gpu_restore_shared')
    a.label('clean_gpu');check(lease_state,0);check(lease_state+4,0)
    # Backup never wrote VRAM. On setup rejection do not restore stale pixels
    # into an owner which may have changed. Fence then retire only own metadata.
    check(gpu_state,2);gpu(4);pending_result();a.li('t6',gpu_state)
    for off in range(0,32,4):a.sw('zero',off,'t6')
    a.jump('clean_done')
    a.label('gpu_restore_shared');read(gpu_state);a.li('t1',3);a.b(4,'t0','t1','restore_poll')
    a.li('t1',2);a.b(4,'t0','t1','restore_begin');a.ck('t0',7,'fault')
    a.label('restore_begin');gpu(1);a.jump('restore_result')
    a.label('restore_poll');gpu(2)
    a.label('restore_result');pending_result();check(gpu_state,4)
    a.li('t0',CLEAN_RETIRE);a.b(4,'s5','t0','clean_done');later(RESTORE_CPU)
    a.label('restore_cpu');gpu(4);pending_result();lease('restore');a.ck('v0',1,'fault');check(lease_state,0);setphase(DONE);a.jump('success')
    a.label('clean_done');setphase(CLEAN_DONE);a.jump('clean_reject')
    a.label('fault');setphase(FAULT)
    a.label('reject');a.li('v0',-2);a.jump('out')
    a.label('clean_reject');a.li('v0',-1);a.jump('out')
    a.label('pending');a.li('v0',0);a.jump('out')
    a.label('success');a.li('v0',1)
    a.label('out')
    # Only the invocation which acquired busy may clear it.
    a.load('t0',28,'sp');a.b(4,'t0','zero','unlocked')
    a.sw('zero',20,'s0')
    a.label('unlocked')
    for i,r in enumerate(regs):a.load(r,4*i,'sp')
    a.add('sp','sp',32);a.jr('ra')
    blob=a.finish()
    if base+len(blob)>0x80800000 or any(base<hi and lo<base+len(blob)for lo,hi in spans):raise ValueError('actual code/state alias')
    if any(any(lo<=entry<hi for lo,hi in spans+[(base,base+len(blob))])for entry in entries.values()):raise ValueError('callback points into transaction/data')
    return blob,a
