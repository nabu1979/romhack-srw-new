# SPDX-License-Identifier: MIT
"""Unintegrated NEW music raw bridge adapted from SRW3's selected ownership flow.

Main worker only; SDK pointers/SEQ/VAB/SPU consumers stay original. Caller owns
non-reentrant plan and busy state. check_idle() returns1 unlocked or0 unlocked;
no IRQ mask may be retained across raw copies. Publication follows successful
native read, exact normalized request revalidation and post-copy idle checks.
This contract requires source-backed absence of IRQ-side new staging producers;
it is not a hardware timing proof or an all-read interceptor.
"""
from resident_loader import Asm,need
import music_raw_request_native as plan
NATIVE=0x80032A8C
SAVED=['at','v1','a0','a1','a2','a3']+[f't{i}'for i in range(10)]+['ra']
FRAME=224;SAVE=32;SNAP=112;RESULT=160;RET1=164;HANDLE=168;POINTER=172

def generate(base,busy,plan_state,plan_entry,pool,check_idle):
 need(set(('lookup','reserve','publish','release','abort'))<=set(pool),'pool API')
 need(all(type(x)is int and x%4==0 and 0x80200000<=x<0x80800000 for x in [base,busy,plan_state,plan_entry,check_idle,*pool.values()]),'owned helper geometry')
 need(not plan_state<=busy<plan_state+plan.STATE_SIZE,'busy/plan alias')
 a=Asm(base)
 def read(addr,r='t0'):a.li('t9',addr);a.load(r,0,'t9')
 def original(r):a.load(r,SAVE+4*SAVED.index(r),'sp')
 def restore():
  for i,r in enumerate(SAVED):a.load(r,SAVE+4*i,'sp')
  a.add('sp','sp',FRAME)
 def normalize(fail):
  a.load('t0',SAVE+4*SAVED.index('a3'),'sp');a.sw('t0',16,'sp')
  for out,old in [('a0','ra'),('a1','a0'),('a2','a1'),('a3','a2')]:
   a.load(out,SAVE+4*SAVED.index(old),'sp')
  a.call(plan_entry);a.ck('v0',1,fail)
 def verify(fail):
  normalize(fail);a.li('t9',plan_state)
  for i in range(plan.STATE_SIZE//4):
   a.load('t0',i*4,'t9');a.load('t1',SNAP+i*4,'sp');a.b(5,'t0','t1',fail)
 def api(name):a.load('a0',HANDLE,'sp');a.call(pool[name])
 def copy(label,src,dst):
  # All raw spans are sector-rounded and therefore divisible by32.
  a.load('t0',src,'sp');a.load('t1',dst,'sp');a.load('t2',SNAP+plan.SPAN,'sp');a.shift(2,'t2','t2',5)
  a.label(label);regs=['t3','t4','t5','t6','t7','t8','t9','a2']
  for i,r in enumerate(regs):a.i(35,r,'t0',4*i,'lw')
  for i,r in enumerate(regs):a.sw(r,4*i,'t1')
  a.add('t0','t0',32);a.add('t1','t1',32);a.add('t2','t2',-1);a.b(5,'t2','zero',label)
 a.label('entry');a.add('sp','sp',-FRAME)
 for i,r in enumerate(SAVED):a.sw(r,SAVE+4*i,'sp')
 read(busy);a.b(5,'t0','zero','original_tail');a.li('t0',1);a.li('t9',busy);a.sw('t0',0,'t9')
 normalize('clear_tail');a.li('t9',plan_state)
 for i in range(plan.STATE_SIZE//4):a.load('t0',i*4,'t9');a.sw('t0',SNAP+i*4,'sp')
 a.call(check_idle);a.ck('v0',1,'cold')
 a.li('a0',plan_state+plan.KEY);a.load('a1',SNAP+plan.SPAN,'sp');a.call(pool['lookup']);a.b(4,'v0','zero','cold')
 a.sw('v0',HANDLE,'sp');a.sw('v1',POINTER,'sp');verify('hit_reject')
 copy('hit_copy',POINTER,SNAP+plan.DEST)
 a.call(check_idle);a.ck('v0',1,'hit_reject');verify('hit_reject');api('release');a.ck('v0',1,'cold')
 a.load('v0',SNAP+plan.RESULT,'sp');a.jump('done')
 a.label('hit_reject');api('release')
 a.label('cold')
 for r in ('a0','a1','a2','a3'):original(r)
 a.call(NATIVE);a.sw('v0',RESULT,'sp');a.sw('v1',RET1,'sp')
 a.load('t0',SNAP+plan.RESULT,'sp');a.b(5,'v0','t0','cold_return')
 verify('cold_return');a.call(check_idle);a.ck('v0',1,'cold_return')
 a.li('a0',plan_state+plan.KEY);a.load('a1',SNAP+plan.SPAN,'sp');a.call(pool['reserve']);a.b(4,'v0','zero','cold_return')
 a.sw('v0',HANDLE,'sp');a.sw('v1',POINTER,'sp');verify('abort')
 copy('fill_copy',SNAP+plan.DEST,POINTER)
 a.call(check_idle);a.ck('v0',1,'abort');verify('abort');api('publish');a.b(4,'v0','zero','abort');api('release');a.jump('cold_return')
 a.label('abort');api('abort')
 a.label('cold_return');a.load('v0',RESULT,'sp');a.load('t0',RET1,'sp');a.sw('t0',SAVE+4*SAVED.index('v1'),'sp')
 a.label('done');a.li('t9',busy);a.sw('zero',0,'t9');restore();a.jr('ra')
 a.label('clear_tail');a.li('t9',busy);a.sw('zero',0,'t9')
 a.label('original_tail');restore();a.jump(NATIVE)
 blob=a.finish();end=base+len(blob)
 for lo,hi in [(busy,busy+4),(plan_state,plan_state+plan.STATE_SIZE)]:need(not(base<hi and lo<end),'code/state alias')
 need(end<=0x80800000,'code bounds');return blob,a
