# SPDX-License-Identifier: MIT
"""SRW3 shared-pool emitted-MIPS cases adapted to NEW addresses. No game I/O."""
from pathlib import Path
from collections import defaultdict
import json,hashlib,unittest
import music_raw_pool as p
import native_mips as m
class PoolTests(unittest.TestCase):
 def test_reference_contract_at_new_addresses(self):
  BASE=0x8023D000;META=0x80250000;PAYLOAD=0x80300000;KEY=0x80251000;SOURCE=0x80100001;END=0x8ffffff0
  x=p.emit(BASE,META,PAYLOAD);v=m.Machine(m.words(x['code'],BASE),BASE,[0]*32);v.memory=defaultdict(int)
  def run(name,*args):
   v.pc=x['entries'][name];v.next_pc=v.pc+4;v.pending_load=None;v.r[29]=0x801ff000;v.r[31]=END
   for i in range(4):v.r[4+i]=args[i] if i<len(args) else 0
   old=v.r[16:24];n=1000000
   while v.pc!=END and n:v.step();n-=1
   assert n and v.r[16:24]==old and v.r[29]==0x801ff000 and not v.load_hazards
   return v.r[2],v.r[3]
  def key(id,ns=1,off=0,length=0,version=1):
   for i,z in enumerate([ns,id,off,length,version]):v.put(KEY+4*i,z)
   return KEY
  def entry(h):return META+32+((h&127)-1)*p.RECORD
  def image(id,body=b'normalized'):
   h,ptr=run('reserve',key(id),len(body)+2);assert h and ptr
   for i,z in enumerate(b'PX'+body):v.put(SOURCE+i,z,1)
   assert run('copy',h,SOURCE,len(body)+2,0)[0]==1
   assert run('publish',h)==(h,ptr)
   assert bytes(v.get(ptr+i,1) for i in range(len(body)+2))==b'PX'+body
   return h,ptr
  assert run('init')[0]==1
  # Invisible reservation, successful publication, multiple concurrent refcount pins.
  ha,pa=run('reserve',key(10),31);assert ha and run('lookup',KEY,0)==(0,0)
  before=bytes(v.get(META+i,1) for i in range(p.META_BYTES));assert run('reserve',KEY,31)==(0,0);assert bytes(v.get(META+i,1) for i in range(p.META_BYTES))==before
  for i in range(31):v.put(SOURCE+i,i*3&255,1)
  assert run('copy',ha,SOURCE,31,0)[0]==1
  assert run('publish',ha)==(ha,pa)
  assert run('lookup',KEY,32)==(0,0) and v.get(entry(ha)+20)==1
  assert run('lookup',KEY,31)==(ha,pa) and v.get(entry(ha)+20)==2
  assert run('release',ha)[0]==1 and v.get(entry(ha)+20)==1
  # New music load reservation + older playing music + image pin coexist.
  hm,pm=run('reserve',key(20,2,123,17),2048);assert hm
  hi,pi=image(30,b'RGB');assert hi and pi!=pm and pm!=pa
  assert run('lookup',key(30),0)==(hi,pi);assert v.get(entry(hi)+20)==2
  assert run('abort',hm)[0]==1 and run('publish',hm)==(0,0)
  assert run('abort',ha)==(0,0) # published cannot be aborted
  # Failed/unsupported writes remain invisible and leave reserved data unchanged.
  hf,pf=run('reserve',key(40),16)
  for src,size,off in [(0x7fffffff,1,0),(0x801fffff,2,0),(0x80200000,1,0),(SOURCE,17,0),(SOURCE,1,16),(SOURCE,2,0xffffffff)]:
   old=bytes(v.get(pf+i,1) for i in range(16));assert run('copy',hf,src,size,off)==(0,0);assert bytes(v.get(pf+i,1) for i in range(16))==old
  assert run('lookup',key(40),0)==(0,0);assert run('release',hf)==(0,0);assert run('abort',hf)[0]==1
  # Namespace, offset, logical length and version distinguish keys exactly.
  for kw in [dict(ns=2),dict(off=1),dict(length=1),dict(version=2)]:assert run('lookup',key(30,**kw),0)==(0,0)
  # A-B-A normalized synthetic content, independent allocation length vs key length.
  run('init');h1,p1=image(1,b'A'*19);run('release',h1);h2,p2=image(2,b'B'*47);run('release',h2)
  assert run('lookup',key(1),0)==(h1,p1);assert bytes(v.get(p1+i,1) for i in range(21))==b'PX'+b'A'*19
  run('release',h1)
  # Entry LRU pressure never evicts a pin or a reservation.
  run('init');h1,p1=image(1);run('release',h1);h2,p2=image(2) # held active
  hr,pr=run('reserve',key(3,2,55,55),64)
  for id in range(4,65):h,_=image(id);run('release',h)
  hnew,pnew=image(65);assert pnew==p1 and hnew!=h1
  assert run('release',h1)==(0,0) and run('abort',h1)==(0,0) and run('publish',h1)==(0,0)
  assert run('lookup',key(2),0)==(h2,p2)
  assert v.get(entry(hr))==1 and v.get(entry(hr)+4)==hr
  # Arena fragmentation + refcounts: both pinned/pending extents are protected.
  run('init')
  h0,p0=run('reserve',key(1),2*1024*1024);run('publish',h0) # pinned
  h1,p1=run('reserve',key(2),2*1024*1024);run('publish',h1);run('release',h1)
  h2,p2=run('reserve',key(3),1024*1024) # pending
  h3,p3=run('reserve',key(4),1024*1024);assert p3==p1 and h3
  assert v.get(entry(h0))==2 and v.get(entry(h2))==1
  assert run('reserve',key(5),p.PAYLOAD_BYTES+1)==(0,0)
  # Caller key cannot alias allocator metadata or an evictable payload.
  assert run('reserve',META,16)==(0,0)
  assert run('reserve',PAYLOAD,16)==(0,0)
  # Monotonic generation never wraps to reuse an old handle.
  run('init');v.put(META+8,p.MAX_GENERATION);assert run('reserve',key(1),16)==(0,0)
  # Metadata/code/payload isolation and explicit MIPS load/control delay slots.
  for i,r in enumerate(x['rows']):
   w=r['word'];op=w>>26
   if op in (35,36,2,3,4,5) or(op==0 and w&63 in (8,9)):assert x['rows'][i+1]['word']==0
  assert BASE+len(x['code'])<=META and META+p.META_BYTES<=PAYLOAD and PAYLOAD+p.PAYLOAD_BYTES==0x80800000
  print(json.dumps({'status':'PASS','emitted_bytes':len(x['code']),'meta_bytes':p.META_BYTES,'payload_bytes':p.PAYLOAD_BYTES,'handle':'serial25bits<<7 | (index+1)','cases':['reservation_invisible','publish_and_multiple_pins','music_old_new_image_concurrent','duplicate_no_mutation','minimum_allocation','failed_copy_abort','all_typed_key_fields','image_A_B_A','LRU_pin_reservation_protection','stale_handle_rejected','variable_arena_pressure','generation_wrap','MIPS_ABI_delay'],'game_execution':False,'source_sha256':hashlib.sha256(Path(p.__file__).read_bytes()).hexdigest()}))
  
if __name__=='__main__':unittest.main()

