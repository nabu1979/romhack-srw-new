"""Authored shared variable-extent resident pool, MIPS-I emitter.
Typed keys; reservation publication is separate from successful original I/O.
No original media, decoding, SPU/GPU operations or game RAM writes.
"""
# Adapted from the user's authored SRW3 selected shared-pool implementation.
# Reference: romhack-srw3-rebuild@6f8c633f, music-resident-native/shared_pool/shared_pool.py.
# Algorithm/API retained; assembler delay emission and NEW default placements are explicit.
from types import SimpleNamespace
from resident_loader import Asm
class _Assembler(Asm):
 def b(self,*args):
  super().b(*args);self.rows.pop() # reference emitter emits the delay nop explicitly
 def j(self,target,link=False):
  super().jump(target,link);self.rows.pop()
 def jr(self,reg):
  super().jr(reg);self.rows.pop()
 def shift(self,fn,d,t,n,name=None):super().shift(fn,d,t,n)
m=SimpleNamespace(Assembler=_Assembler)
SLOTS=64;RECORD=48;META_BYTES=32+SLOTS*RECORD;PAYLOAD_BYTES=5*1024*1024
MAGIC=0x53525032;MAX_GENERATION=0x1ffffff
# Header: magic0, LRUclock4, nextgeneration8, reserved12..31.
# Entry: state0(free/reserved/published=0/1/2), handle4, bytes8, offset12,
# alignedspan16, refs20, LRUage24, key5words28..47.
def emit(base=0x8023D000,meta=0x80250000,payload=0x80300000):
 if base&3 or meta&15 or payload&15:raise ValueError('alignment')
 if not(0x80208000<=meta and meta+META_BYTES<=payload and payload+PAYLOAD_BYTES<=0x80800000):raise ValueError('metadata/payload allocation')
 a=m.Assembler(base)
 def ld(r,o,b):a.i(35,r,b,o,'lw');a.nop()
 def st(r,o,b):a.i(43,r,b,o,'sw')
 def eq(x,y,l):a.b(4,x,y,l);a.nop()
 def ne(x,y,l):a.b(5,x,y,l);a.nop()
 def j(l):a.j(l);a.nop()
 def call(l):a.j(l,True);a.nop()
 def frame(name):
  a.label(name);a.add('sp','sp',-64)
  for i,r in enumerate(['s0','s1','s2','s3','s4','s5','s6','s7','ra']):st(r,16+4*i,'sp')
  a.li('s0',meta)
 def ready():ld('t0',0,'s0');a.li('t1',MAGIC);ne('t0','t1','no')
 def tick():ld('t0',4,'s0');a.add('t0','t0',1);eq('t0','zero','no');st('t0',4,'s0')
 def record_ptr(dst,index):
  a.shift(0,'t8',index,5,'sll');a.shift(0,'t9',index,4,'sll');a.rr(33,dst,'t8','t9','addu');a.rr(33,dst,dst,'s0','addu');a.add(dst,dst,32)
 def keyguard():
  a.i(12,'t0','s1',3,'andi');ne('t0','zero','no');a.li('t0',0x80000000);a.rr(43,'t1','s1','t0','sltu');ne('t1','zero','no');a.li('t0',0x807fffec);a.rr(43,'t1','t0','s1','sltu');ne('t1','zero','no')
  # Key storage is caller-owned and cannot be evicted/rewritten by this allocator.
  a.add('t2','s1',20)
  for n,(lo,hi) in enumerate([(meta,meta+META_BYTES),(payload,payload+PAYLOAD_BYTES)]):
   label='key_safe_'+str(len(a.rows))+'_'+str(n);a.li('t0',hi);a.rr(43,'t1','s1','t0','sltu');eq('t1','zero',label);a.li('t0',lo);a.rr(43,'t1','t0','t2','sltu');ne('t1','zero','no');a.label(label)
 def entry_return():
  ld('v0',4,'s6');ld('v1',12,'s6');a.li('t0',payload);a.rr(33,'v1','v1','t0','addu');j('return')
 frame('init');a.mov('t0','s0');a.li('t1',META_BYTES//4);a.label('init_loop');st('zero',0,'t0');a.add('t0','t0',4);a.add('t1','t1',-1);ne('t1','zero','init_loop');a.li('t0',MAGIC);st('t0',0,'s0');j('yes')
 frame('lookup');ready();a.mov('s1','a0');a.mov('s5','a1');keyguard();a.add('s6','s0',32);a.li('s3',SLOTS)
 a.label('lookup_loop');ld('t0',0,'s6');a.li('t1',2);ne('t0','t1','lookup_next')
 for o in range(0,20,4):ld('t0',o,'s1');ld('t1',28+o,'s6');ne('t0','t1','lookup_next')
 ld('t0',8,'s6');a.rr(43,'t1','t0','s5','sltu');ne('t1','zero','no');ld('t0',20,'s6');a.add('t0','t0',1);eq('t0','zero','no');a.mov('s4','t0');tick();st('t0',24,'s6');st('s4',20,'s6');entry_return()
 a.label('lookup_next');a.add('s6','s6',RECORD);a.add('s3','s3',-1);ne('s3','zero','lookup_loop');j('no')
 frame('reserve');ready();a.mov('s1','a0');a.mov('s4','a1');keyguard();eq('s4','zero','no');a.li('t0',PAYLOAD_BYTES);a.rr(43,'t1','t0','s4','sltu');ne('t1','zero','no');ld('t0',8,'s0');a.li('t1',MAX_GENERATION);eq('t0','t1','no')
 # Refuse duplicate keys including invisible reservations (caller may wait/fallback).
 a.add('t0','s0',32);a.li('t1',SLOTS);a.label('duplicate_loop');ld('t2',0,'t0');eq('t2','zero','duplicate_next')
 for o in range(0,20,4):ld('t2',o,'s1');ld('t3',28+o,'t0');ne('t2','t3','duplicate_next')
 j('no');a.label('duplicate_next');a.add('t0','t0',RECORD);a.add('t1','t1',-1);ne('t1','zero','duplicate_loop')
 tick();a.add('s5','s4',15);a.li('t0',0xfffffff0);a.rr(36,'s5','s5','t0','and')
 a.label('retry');a.add('t0','s0',32);a.li('t1',1);a.mov('s6','zero');a.mov('s2','zero');a.mov('t4','zero');a.li('t5',0xffffffff)
 a.label('slots_loop');ld('t2',0,'t0');ne('t2','zero','slots_live');a.mov('s6','t0');a.mov('s2','t1');j('slots_next')
 a.label('slots_live');a.li('t3',2);ne('t2','t3','slots_next');ld('t2',20,'t0');ne('t2','zero','slots_next');ld('t2',24,'t0');a.rr(43,'t3','t2','t5','sltu');eq('t3','zero','slots_next');a.mov('t5','t2');a.mov('t4','t0')
 a.label('slots_next');a.add('t0','t0',RECORD);a.add('t1','t1',1);a.i(11,'t2','t1',SLOTS+1,'sltiu');ne('t2','zero','slots_loop');eq('s6','zero','evict')
 a.mov('s7','zero');a.label('fit_restart');a.rr(33,'t6','s7','s5','addu');a.li('t0',PAYLOAD_BYTES);a.rr(43,'t1','t0','t6','sltu');ne('t1','zero','evict');a.add('t0','s0',32);a.li('t1',SLOTS)
 a.label('fit_loop');ld('t2',0,'t0');eq('t2','zero','fit_next');ld('t2',12,'t0');ld('t3',16,'t0');a.rr(33,'t3','t2','t3','addu');a.rr(43,'t8','s7','t3','sltu');eq('t8','zero','fit_next');a.rr(43,'t8','t2','t6','sltu');eq('t8','zero','fit_next');a.mov('s7','t3');j('fit_restart')
 a.label('fit_next');a.add('t0','t0',RECORD);a.add('t1','t1',-1);ne('t1','zero','fit_loop');j('allocate')
 a.label('evict');eq('t4','zero','no');st('zero',0,'t4');j('retry')
 a.label('allocate');ld('t0',8,'s0');a.add('t0','t0',1);st('t0',8,'s0');a.shift(0,'t0','t0',7,'sll');a.rr(37,'t0','t0','s2','or');st('t0',4,'s6');st('s4',8,'s6');st('s7',12,'s6');st('s5',16,'s6');a.li('t0',1);st('t0',20,'s6');ld('t0',4,'s0');st('t0',24,'s6')
 for o in range(0,20,4):ld('t0',o,'s1');st('t0',28+o,'s6')
 a.li('t0',1);st('t0',0,'s6');entry_return()
 # Helpers validate exact current-generation handle and a nonfree entry.
 for name in ['publish','release','abort']:
  frame(name);ready();call('resolve');eq('v0','zero','no');ld('t0',0,'s6')
  if name=='publish':
   a.li('t1',1);ne('t0','t1','no');a.li('t0',2);st('t0',0,'s6');entry_return()
  elif name=='abort':
   a.li('t1',1);ne('t0','t1','no');ld('t0',20,'s6');ne('t0','t1','no');st('zero',0,'s6');j('yes')
  else:
   a.li('t1',2);ne('t0','t1','no');ld('t0',20,'s6');eq('t0','zero','no');a.add('t0','t0',-1);st('t0',20,'s6');j('yes')
 frame('copy');ready();a.mov('s1','a1');a.mov('s2','a2');a.mov('s3','a3');call('resolve');eq('v0','zero','no');ld('t0',0,'s6');a.li('t1',1);ne('t0','t1','no')
 # Byte copies accept unaligned originals but must stay entirely below2MiB.
 a.li('t0',0x80000000);a.rr(43,'t1','s1','t0','sltu');ne('t1','zero','no');a.rr(33,'t0','s1','s2','addu');a.rr(43,'t1','t0','s1','sltu');ne('t1','zero','no');a.li('t1',0x80200000);a.rr(43,'t2','t1','t0','sltu');ne('t2','zero','no')
 a.rr(33,'t0','s3','s2','addu');a.rr(43,'t1','t0','s3','sltu');ne('t1','zero','no');ld('t1',8,'s6');a.rr(43,'t2','t1','t0','sltu');ne('t2','zero','no')
 ld('t0',12,'s6');a.li('t1',payload);a.rr(33,'t0','t0','t1','addu');a.rr(33,'t0','t0','s3','addu');eq('s2','zero','yes')
 a.label('copy_loop');a.i(36,'t1','s1',0,'lbu');a.nop();a.i(40,'t1','t0',0,'sb');a.add('s1','s1',1);a.add('t0','t0',1);a.add('s2','s2',-1);ne('s2','zero','copy_loop');j('yes')
 a.label('yes');a.li('v0',1);a.li('v1',0);j('return');a.label('no');a.li('v0',0);a.li('v1',0)
 a.label('return')
 for i,r in enumerate(['s0','s1','s2','s3','s4','s5','s6','s7','ra']):ld(r,16+4*i,'sp')
 a.add('sp','sp',64);a.jr('ra');a.nop()
 a.label('resolve');a.i(12,'t0','a0',0x7f,'andi');eq('t0','zero','resolve_no');a.i(11,'t1','t0',SLOTS+1,'sltiu');eq('t1','zero','resolve_no');a.add('t0','t0',-1);record_ptr('s6','t0');ld('t0',0,'s6');eq('t0','zero','resolve_no');ld('t0',4,'s6');ne('t0','a0','resolve_no');a.li('v0',1);a.jr('ra');a.nop();a.label('resolve_no');a.li('v0',0);a.jr('ra');a.nop()
 blob=a.finish()
 if not(0x80208000<=base and base+len(blob)<=meta):raise ValueError('code overlaps core/metadata')
 return {'code':blob,'rows':a.rows,'entries':{k:a.labels[k] for k in ['init','reserve','lookup','publish','release','abort','copy']},'meta_bytes':META_BYTES,'payload_bytes':PAYLOAD_BYTES,'record_bytes':RECORD}

