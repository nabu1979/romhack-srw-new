# SPDX-License-Identifier: MIT
"""Unintegrated owner shell for early player-confirmation input.

Caller must install observe at every original VM dispatch and reset before the
existing root/restore bridges. No hooks are installed here. Passive samples
read the BIOS-owned packed current value; they never call BIOS or edit native
mapped/repeat fields. Actual BIOS IRQ update timing remains an external bound.
"""
from resident_loader import Asm,need
from skip_core import IP,OPCODE,DEPTH,STACK,OVERLAY
from skip_single_press_v2 import STATE as OLD,GEN as OLD_GEN
ACTIVE,GEN,ROOT,EPOCH,COUNT=0,4,8,12,16
PREFIX=32;MAPPING=96;OUTPUT_MAPPING=180;SIZE=272
MAPPING_WORDS=21;OUTPUT_WORDS=20;OUTPUT_TABLE=0x801033F8
ROOT_FIELD=0x8007253C;SYSTEM_ROOT=0x80072540;MUSIC_OFFSET=0x1BF9;REMAP=0x800FCD70;PAD=0x8007A40C
# Original known music child dispatch operand positions, not arbitrary range.
CHILD_OPS={0x8007420A:0x0F,0x8007420E:0x0F,0x80074215:0x0F,
 0x80074218:0x0F,0x8007421B:0x0A,0x8007421E:0x0F,
 0x80074220:0x0A,0x80074223:0x0F,0x80074225:0x0A,
 0x80074228:0x0F,0x80074235:0x0F,0x80074237:0x0F,
 0x80074239:0x03,0x8007423C:0x0F,0x8007423E:0x0F,
 0x80074240:0x0F,0x80074242:0x03,0x80074245:0x0F,
 0x80074248:0x0A,0x8007424B:0x08}
SAVED=['at','v1','a0','a1','a2','a3']+[f't{i}'for i in range(10)]+['ra']
FRAME=80

def generate(base,state,engine,*,ready,epoch,adapter_gen,native_ready=None):
 need(set(('begin','sample','consume','reset'))<=set(engine),'explicit engine API')
 need(all(type(p)is int and p%4==0 and 0x80200000<=p<0x80800000 for p in (base,state,ready,epoch,adapter_gen,*engine.values())),'aligned expanded bindings')
 need(state+SIZE<=0x80800000,'bounded owner state')
 need(all(not state<=p<state+SIZE for p in (ready,epoch,adapter_gen,*engine.values())),'owner/external-binding alias')
 a=Asm(base);serial=[0]
 def label(s):serial[0]+=1;return s+str(serial[0])
 def save(name):
  a.label(name);a.add('sp','sp',-FRAME)
  for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
 def done():
  for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
  a.add('sp','sp',FRAME);a.jr('ra')
 def read(p,r='t0'):a.li('t9',p);a.load(r,0,'t9')
 def put(p,r):a.li('t9',p);a.sw(r,0,'t9')
 def eq(p,n,fail):read(p);a.ck('t0',n,fail)
 def compare(live,stored,fail):read(live);read(stored,'t1');a.b(5,'t0','t1',fail)
 def snapshot(src,dst,n):
  if n==1:read(src);put(dst,'t0');return
  a.li('t3',src);a.li('t4',dst);a.li('t2',n);loop=label('copy');a.label(loop)
  a.load('t0',0,'t3');a.sw('t0',0,'t4');a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero',loop)
 def compare_words(src,dst,n,fail):
  a.li('t3',src);a.li('t4',dst);a.li('t2',n);loop=label('equal');a.label(loop)
  a.load('t0',0,'t3');a.load('t1',0,'t4');a.b(5,'t0','t1',fail)
  a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero',loop)
 def mapped():
  read(PAD,'a0');a.rr(39,'a0','a0','zero','nor');a.li('a1',REMAP)
  a.call(0x800DCD68);a.i(12,'a0','v0',0xFFFF,'andi')
 # Guard may clobber volatile registers; every public helper saves those.
 a.label('guard');eq(state+ACTIVE,1,'guard_no');eq(ready,1,'guard_no');eq(OVERLAY,1,'guard_no')
 eq(SYSTEM_ROOT+0xD0,MUSIC_OFFSET,'guard_no')
 if native_ready is not None:eq(native_ready,1,'guard_no')
 for live,stored in ((OLD+OLD_GEN,state+GEN),(adapter_gen,state+GEN),(ROOT_FIELD,state+ROOT),(epoch,state+EPOCH)):compare(live,stored,'guard_no')
 read(state+COUNT,'t2');a.add('t0','t2',-1);a.i(11,'t0','t0',16,'sltiu');a.b(4,'t0','zero','guard_no')
 read(DEPTH,'t3');a.b(4,'t2','t3','guard_parent')
 a.add('t0','t2',1);a.b(5,'t0','t3','guard_no');a.i(11,'t0','t3',17,'sltiu');a.b(4,'t0','zero','guard_no')
 a.shift(0,'t0','t2',2);a.li('t1',STACK);a.rr(33,'t0','t0','t1','addu');a.load('t0',0,'t0');a.ck('t0',0x80117319,'guard_no')
 read(IP);a.li('t1',0x8007420A);a.rr(43,'t1','t0','t1','sltu');a.b(5,'t1','zero','guard_no')
 a.li('t1',0x8007424C);a.rr(43,'t1','t0','t1','sltu');a.b(4,'t1','zero','guard_no');a.jump('guard_prefix')
 a.label('guard_parent');read(IP);a.li('t1',0x80117317);a.rr(43,'t1','t0','t1','sltu');a.b(5,'t1','zero','guard_no')
 a.li('t1',0x80117320);a.rr(43,'t1','t0','t1','sltu');a.b(4,'t1','zero','guard_no')
 a.label('guard_prefix');a.li('t3',STACK);a.li('t4',state+PREFIX)
 a.label('prefix_loop');a.load('t0',0,'t3');a.load('t1',0,'t4');a.b(5,'t0','t1','guard_no')
 a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero','prefix_loop')
 compare_words(REMAP,state+MAPPING,MAPPING_WORDS,'guard_no')
 compare_words(OUTPUT_TABLE,state+OUTPUT_MAPPING,OUTPUT_WORDS,'guard_no')
 a.li('v0',1);a.jr('ra');a.label('guard_no');a.li('v0',0);a.jr('ra')
 # Dispatcher observe returns 1 only when an authenticated window remains.
 save('observe');eq(IP,0x80117317,'existing');eq(OPCODE,0x0F,'invalidate')
 if native_ready is not None:eq(native_ready,1,'invalidate')
 eq(ROOT_FIELD,SYSTEM_ROOT,'invalidate');eq(SYSTEM_ROOT+0xD0,MUSIC_OFFSET,'invalidate')
 eq(ready,1,'invalidate');eq(OVERLAY,1,'invalidate');compare(OLD+OLD_GEN,adapter_gen,'invalidate')
 read(DEPTH,'t2');a.add('t0','t2',-1);a.i(11,'t0','t0',16,'sltiu');a.b(4,'t0','zero','invalidate')
 a.add('t0','t2',-1);a.shift(0,'t0','t0',2);a.li('t1',STACK);a.rr(33,'t0','t0','t1','addu');a.load('t0',0,'t0')
 a.li('t1',0x801165B3);a.b(4,'t0','t1','bind');a.ck('t0',0x801171CD,'invalidate')
 a.label('bind');a.call(engine['reset'])
 snapshot(OLD+OLD_GEN,state+GEN,1);snapshot(ROOT_FIELD,state+ROOT,1);snapshot(epoch,state+EPOCH,1);snapshot(DEPTH,state+COUNT,1)
 read(DEPTH,'t2');a.li('t3',STACK);a.li('t4',state+PREFIX)
 a.label('capture');a.load('t0',0,'t3');a.sw('t0',0,'t4');a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero','capture')
 eq(REMAP+4*(MAPPING_WORDS-1),0,'invalidate')
 snapshot(REMAP,state+MAPPING,MAPPING_WORDS);snapshot(OUTPUT_TABLE,state+OUTPUT_MAPPING,OUTPUT_WORDS);mapped();a.call(engine['begin']);a.ck('v0',1,'invalidate');a.li('t0',1);put(state+ACTIVE,'t0');a.jump('observe_return')
 a.label('existing');a.call('guard');a.ck('v0',1,'invalidate')
 # Only exact known VM commands may advance the window.
 for ip,op in {0x8011731A:0x0A,0x8011731D:0x2A,**CHILD_OPS}.items():
  next_=label('next');eq(IP,ip,next_);eq(OPCODE,op,'invalidate');a.jump('observe_return');a.label(next_)
 a.jump('invalidate');a.label('observe_return');a.li('v0',1);done()
 save('sample');a.call('guard');a.ck('v0',1,'invalidate');mapped();a.call(engine['sample']);done()
 save('consume');eq(IP,0x8011731F,'invalidate');eq(OPCODE,0x2A,'invalidate');compare(DEPTH,state+COUNT,'invalidate')
 a.call('guard');a.ck('v0',1,'invalidate');mapped();a.call(engine['sample']);a.call(engine['consume']);put(state+ACTIVE,'zero');done()
 save('reset');a.label('invalidate');put(state+ACTIVE,'zero');a.call(engine['reset']);a.li('v0',0);done()
 blob=a.finish();need(base+len(blob)<=0x80800000,'code bound');need(not(base<state+SIZE and state<base+len(blob)),'owner alias')
 return blob,a
