# SPDX-License-Identifier: MIT
"""Unintegrated native presentation lifecycle controller, not a display hook.

Callbacks are REAL integration obligations, not completion evidence. `admit`
returns1 only after pre-bypass context/result/resource feasibility checks.
`acquire` returns1 after backup+owned lease,0 while pending,-1 only if no lease
exists or own rollback fully finished,-2 on an active fault. After acquire,
start/step/restore return0 pending,1 complete,negative fault. `step` includes
all owned task retirement and GPU fence; restore includes full VRAM/RAM return.
No original result commit is called here. One normal frame follows restore.
Outer93 guard MUST verify the original VM owner each call. Cold init zeroes state.
"""
from resident_loader import Asm
PHASE,GEN,SEQ,FRAME,RESULT=0,4,8,12,16
IDLE,ACQUIRE,START,RUN,RESTORE,NORMAL_FRAME,CONSUMED,FAULT=range(8)
NAMES=('admit','acquire','start','step','restore')

def generate(base,state,callbacks):
    if base&3 or state&3 or not 0x80200000<=base<state<0x80800000-32:raise ValueError('controller ownership')
    if set(callbacks)!=set(NAMES) or any(v&3 or not 0x80200000<=v<0x80800000 for v in callbacks.values()):raise ValueError('explicit callbacks')
    a=Asm(base)
    regs=('ra','s0','s1','s2','s3','s4')
    a.add('sp','sp',-32)
    for i,r in enumerate(regs):a.sw(r,i*4,'sp')
    a.li('s0',state);a.mov('s1','a0');a.mov('s2','a1');a.mov('s3','a2')
    a.b(4,'s2','zero','reject')
    a.load('s4',PHASE,'s0');a.b(4,'s4','zero','admit')
    a.li('t0',CONSUMED);a.b(4,'s4','t0','consumed')
    a.load('t0',GEN,'s0');a.b(5,'t0','s1','wrong_owner')
    a.load('t0',SEQ,'s0');a.b(5,'t0','s2','wrong_owner')
    a.li('t0',FAULT);a.b(4,'s4','t0','wait')
    a.load('t0',FRAME,'s0');a.b(4,'t0','s3','wait')
    a.sw('s3',FRAME,'s0')
    for phase,name in ((ACQUIRE,'acquire'),(START,'start'),(RUN,'step'),(RESTORE,'restore'),(NORMAL_FRAME,'complete')):
        a.li('t0',phase);a.b(4,'s4','t0',name)
    a.jump('fault')
    a.label('consumed');a.load('t0',RESULT,'s0');a.b(5,'t0','zero','wrong_owner');a.load('t0',GEN,'s0');a.b(5,'t0','s1','admit')
    a.load('t0',SEQ,'s0');a.b(5,'t0','s2','admit');a.jump('wrong_owner')
    def invoke(name):
        a.mov('a0','s1');a.mov('a1','s2');a.mov('a2','s3');a.mov('a3','s0');a.call(callbacks[name])
    def next_phase(p):
        a.li('t0',p);a.sw('t0',PHASE,'s0');a.jump('wait')
    a.label('admit');a.sw('zero',RESULT,'s0');invoke('admit');a.li('t0',1);a.b(5,'v0','t0','reject')
    a.sw('s1',GEN,'s0');a.sw('s2',SEQ,'s0');a.sw('s3',FRAME,'s0');next_phase(ACQUIRE)
    a.label('acquire');invoke('acquire');a.b(4,'v0','zero','wait')
    a.li('t0',-1);a.b(4,'v0','t0','clean_reject')
    a.li('t0',1);a.b(5,'v0','t0','fault');next_phase(START)
    for name,p in (('start',RUN),('step',RESTORE),('restore',NORMAL_FRAME)):
        a.label(name);invoke(name);a.b(4,'v0','zero','wait')
        a.li('t0',1);a.b(5,'v0','t0','fault');next_phase(p)
    a.label('complete');a.li('t0',CONSUMED);a.sw('t0',PHASE,'s0');a.li('t0',1);a.sw('t0',RESULT,'s0');a.li('v0',1);a.jump('return')
    a.label('clean_reject');a.li('t0',CONSUMED);a.sw('t0',PHASE,'s0');a.li('t0',-1);a.sw('t0',RESULT,'s0')
    a.label('reject');a.li('v0',-1);a.jump('return')
    a.label('wrong_owner');a.li('v0',-2);a.jump('return')
    a.label('fault');a.li('t0',FAULT);a.sw('t0',PHASE,'s0')
    a.label('wait');a.li('v0',0)
    a.label('return')
    for i,r in enumerate(regs):a.load(r,i*4,'sp')
    a.add('sp','sp',32);a.jr('ra')
    blob=a.finish()
    if base+len(blob)>state:raise ValueError('code/state overlap')
    if any(base<=v<base+len(blob) or state<=v<state+32 for v in callbacks.values()):raise ValueError('callback alias')
    return blob,a
