"""Native lookup/pop/re-request model. No audio or CD transfer executed."""
from pathlib import Path
import sys,hashlib,json
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/'tools'))
from native_mips import Machine,words
from verify_lzb_native import Trace
boot=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes();assert hashlib.sha256(boot).hexdigest()=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
ram=(ROOT/'private/user_states/NEWBOOTEXE_1.ram').read_bytes();m=Machine(words(boot[2048:],0x80030000),0);m.memory={0x80000000+i:b for i,b in enumerate(ram[:0x200000])};m.memory.update({0x80030000+i:b for i,b in enumerate(boot[2048:])})
GP=0x80072528;STOP=0x81234560;closed=[]
def run(pc,a0=0,a1=0,stop_read=False):
 m.r=[0]*32;m.r[4]=a0;m.r[5]=a1;m.r[28]=GP;m.r[29]=0x801ff000;m.r[31]=STOP;m.pc=pc;m.next_pc=pc+4;m.pending_load=None;m.executed=Trace();m.load_hazards=[]
 while m.pc!=STOP:
  assert m.executed.count<20000
  if stop_read and m.pc==0x80032A8C:return {'caller':hex(m.r[31]-8),'args':[hex(x)for x in m.r[4:8]],'instructions':m.executed.count}
  if m.pc==0x80043328:
   closed.append(m.r[4]);m.r[2]=0;m.pc=m.r[31];m.next_pc=m.pc+4
  else:m.step()
 assert not m.load_hazards
 return m.r[2]
# Explicit synthetic resident stack: one BGM pair, no active voice/player records.
for p in range(0x800814D8,0x80082408,4):m.put(p,0)
for i in range(32):
 p=0x80081C18+28*i;m.put(p+2,0xffff,2);m.put(p+8,0xffff,2);m.put(p+10,0xffff,2)
m.put(GP+0x5b60,2);m.put(GP+0x5b68,1)
m.put(0x800814D8+8,0xff18,2);m.put(0x800814D8+10,0xff18,2)
for p,seq,bank,vab in [(0x800823C8,0xff18,0xffff,0xffff),(0x800823D8,0xffff,0xff18,3)]:
 m.put(p,seq,2);m.put(p+2,bank,2);m.put(p+6,vab,2)
before=[run(0x800349e0,0xff18),run(0x80034a38,0xff18)];assert before==[0x800823c8,0x800823d8]
pop=run(0x80034428);after=[run(0x800349e0,0xff18),run(0x80034a38,0xff18)];assert after==[0,0]and closed==[3]and m.get(GP+0x5b60)==0 and m.get(GP+0x5b68)==0
read=run(0x80034170,0xff18,0x801b0000,True);assert read['caller']=='0x80034204'and read['args']==['0xc','0x801b0000','0x75c93','0x5e2e'],read
r={'status':'PASS_NATIVE_LOOKUP_POP_FIRST_READ_BOUNDARY','boot_sha256':hashlib.sha256(boot).hexdigest(),'before_lookup':[hex(x)for x in before],'after_lookup':after,'SPU_close_stub_calls':closed,'descriptor_count_after_pop':0,'record_count_after_pop':0,'next_request_first_read':read,'limits':['Synthetic one-pair resident stack, no actual song-change gameplay trace.','SPU close43328 is an explicit stub; CD32A8C not executed (stopped at boundary).','Proves native resident eviction can cause reread, not actual frequency or rawcache performance.']}
p=ROOT/'private/research/battle/NEW_MUSIC_RESIDENT_POP_AUDIT.json';p.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
