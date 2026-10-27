# SPDX-License-Identifier: MIT
"""Original callsite/read setup/consumer vs emitted cold/warm music cache.
CD SDK, BIOS memcpy and SPU transfers are explicit boundaries, not hardware.
"""
import unittest,struct,json,hashlib
from pathlib import Path
from native_mips import Machine,words,signed
from verify_lzb_native import Trace
import music_cache_extension as ext
import music_cd_spu_idle as guard
import music_raw_pool as pool
class MergeMachine(Machine):
 """Add little-endian MIPS-I unaligned merge operations, with load delay.
 Adjacent LWL/LWR to one register merge the pending value (MIPS-I rule).
 """
 def step(self):
  w=self.code[self.pc];op=w>>26
  if op not in (34,38,42,46):return super().step()
  pc=self.pc;rs=w>>21&31;rt=w>>16&31;addr=(self.r[rs]+signed(w&65535,16))&0xffffffff;aligned=addr&~3;k=addr&3
  old=self.r[rt];pending=self.pending_load;new=None
  if op in (34,38):
   if pending and pending[0]==rt:old=pending[1]
   mem=self.get(aligned)
   if op==34:shift=(3-k)*8;mask=(1<<shift)-1;value=(old&mask)|((mem<<shift)&0xffffffff)
   else:shift=k*8;mask=(0xffffffff<<(32-shift))&0xffffffff if shift else 0;value=(old&mask)|(mem>>shift)
   new=(rt,value)
  else:
   if op==42:
    for i in range(k+1):
     v=(old>>(8*(3-k+i)))&255;self.put(aligned+i,v,1);self.writes.append((aligned+i,1,v))
   else:
    for i in range(k,4):
     v=(old>>(8*(i-k)))&255;self.put(aligned+i,v,1);self.writes.append((aligned+i,1,v))
  if pending and pending[0]:self.r[pending[0]]=pending[1]
  self.pending_load=new;self.executed.append(pc);self.pc,self.next_pc=self.next_pc,(self.next_pc+4)&0xffffffff

class ConsumerTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.root=Path(__file__).resolve().parents[1];p=cls.root/'private/inputs/main/identity/BOOT.bin'
  if not p.exists():raise unittest.SkipTest('private originals absent')
  cls.boot=p.read_bytes();assert hashlib.sha256(cls.boot).hexdigest()=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
  cls.ram=(cls.root/'private/user_states/NEWBOOTEXE_1.ram').read_bytes()
  cls.dirs={f:struct.unpack_from('<6I',cls.ram,0x780ac+24*f)for f in (12,13)}
  cls.cat=[(f,*struct.unpack_from('<II',cls.boot,2048+t-0x80030000+i*8))for f,t in [(12,0x800863ec),(13,0x80086568)]for i in range(47)]
  cls.image,cls.layout=ext.generate(cls.cat,cls.dirs,1)
  cls.entries=json.loads((cls.root/'private/inputs/main/identity/IDENTITY.json').read_text())['entries']
 def machine(self,candidate):
  m=MergeMachine(words(self.boot[2048:],0x80030000),0)
  m.memory={0x80000000+i:v for i,v in enumerate(self.ram[:0x200000])};m.memory.update({0x80030000+i:v for i,v in enumerate(self.boot[2048:])})
  for f,ws in self.dirs.items():
   for i,w in enumerate(ws):m.put(0x800780ac+24*f+i*4,w)
  if candidate:
   for e in self.layout['scatter_manifest']['code_extents']:
    b=self.image[e['file_offset']:e['file_offset']+e['size']];m.code.update(words(b,e['destination']));m.memory.update({e['destination']+i:v for i,v in enumerate(b)})
   for site in (0x80034204,0x80034240):m.code[site]=0x0c000000|((self.layout['reader_entry']>>2)&0x3ffffff)
   m.r=[0]*32;m.r[29]=0x801ff000;m.r[31]=0x81234560;m.pc=self.layout['init_entry'];m.next_pc=m.pc+4;m.executed=Trace()
   while m.pc!=m.r[31] or m.pc!=0x81234560:
    if m.pc==0x81234560:break
    m.step();assert m.executed.count<1000000
  for p,v in {**guard.WORDS,**guard.SPU_WORDS}.items():m.put(p,v)
  for p,v in guard.BYTES.items():m.put(p,v,1)
  for p,v in [(0x800fe2d0,0x25),(0x8005b938,0),(0x1f801074,0x1d),(0x1f801070,0),(0x1f8010b8,0),(0x1f8010c8,0),(0x1f8010f4,0)]:m.put(p,v)
  m.put(0x1f801800,0x58,1)
  return m
 def raw(self,file,offset,length):
  if hasattr(self,'replacement_archives'):
   data=self.replacement_archives[file];start=offset//2048*2048;span=((offset%2048+length+2047)//2048)*2048
   return data[start:start+span].ljust(span,b'\0')
  e=self.entries['BGM_SEQ.BIN' if file==12 else 'BGM_VAB.BIN'];prefix=offset%2048;span=(prefix+length+2047)//2048*2048;data=bytearray()
  with (self.root/'private/inputs/main/disc/original (Track 1).bin').open('rb')as f:
   for lba in range(e['lba']+offset//2048,e['lba']+offset//2048+span//2048):
    f.seek(lba*2352);sec=f.read(2352);assert len(sec)==2352 and sec[15]==2;data.extend(sec[24:2072])
  return bytes(data)
 def run_consumer(self,m,file,index):
  off,length=struct.unpack_from('<II',self.boot,2048+(0x800863ec if file==12 else 0x80086568)-0x80030000+index*8)
  self.assertIn((file,off,length),self.cat)
  raw=self.raw(file,off,length);dst=0x801b0000;resident=0x80010000;sp=0x801ff000;end=0x80034220 if file==12 else 0x80034258
  regs=[0x11220000+i for i in range(32)];regs[0]=0;regs[4:8]=[file,dst,off,length];regs[16]=0xff00+index;regs[17]=dst;regs[28]=0x80072528;regs[29]=sp;regs[31]=0x81234560
  m.r=regs.copy();m.pc=0x80034204 if file==12 else 0x80034240;m.next_pc=m.pc+4;m.pending_load=None;m.executed=Trace();m.writes=[];m.load_hazards=[];m.put(sp+24,length);m.put(0x80078088,0)
  # Exact native descriptor allocator input: first free low-RAM record.
  m.put(0x80072528+0x5b60,0)
  for p in range(0x800823c8,0x800823e8,4):m.put(p,0)
  m.put(0x800823d0,resident)
  for i in range(len(raw)+32):m.put(dst+i,0xcc,1)
  calls=[];read=0;returnptr=None
  while m.pc!=end:
   assert m.executed.count<3000000,hex(m.pc)
   if m.pc in (0x8003420c,0x80034248):returnptr=m.r[2]
   pc=m.pc;args=m.r[4:8].copy()
   if pc in (0x8004ba74,0x8004ba04,0x8004e4f4,0x8004e5fc,0xa0,0x80043780,0x80043f28):
    calls.append((hex(pc),args))
    if pc==0x8004e4f4:
     assert args[:2]==[len(raw)//2048,dst];read+=1;m.memory.update({dst+i:v for i,v in enumerate(raw)});m.r[2]=1
    elif pc==0x8004e5fc:m.r[2]=0
    elif pc==0x8004ba74:
     assert args[0]==2
     bcd=lambda x:(x>>4)*10+(x&15)
     loc=args[1];actual_lba=bcd(m.get(loc,1))*4500+bcd(m.get(loc+1,1))*75+bcd(m.get(loc+2,1))-150
     expected_lba=self.entries['BGM_SEQ.BIN'if file==12 else 'BGM_VAB.BIN']['lba']+off//2048
     assert actual_lba==expected_lba,(actual_lba,expected_lba)
     m.r[2]=1
    elif pc==0x8004ba04:m.r[2]=2
    elif pc==0xa0:
     assert m.r[9]==0x2a
     dest,src,n=args[:3];buf=bytes(m.get(src+i,1)for i in range(n));m.memory.update({dest+i:v for i,v in enumerate(buf)});m.r[2]=dest
    else:m.r[2]=3
    m.pc=m.r[31];m.next_pc=m.pc+4
   else:m.step()
  self.assertFalse(m.load_hazards);self.assertEqual(returnptr,dst+off%2048);self.assertEqual(m.r[29],sp);self.assertEqual(m.r[16:31],regs[16:31])
  logical=raw[off%2048:off%2048+length];copied=length if file==12 else 2592+struct.unpack_from('<H',logical,18)[0]*512
  self.assertEqual(bytes(m.get(resident+i,1)for i in range(copied)),logical[:copied])
  self.assertEqual(bytes(m.get(dst+len(raw)+i,1)for i in range(32)),bytes([0xcc])*32)
  self.assertEqual(m.get(0x1f801074,2),0x1d)
  return dict(file=file,index=index,offset=off,length=length,raw_span=len(raw),return_pointer=hex(returnptr),consumer_bytes=copied,consumer_sha256=hashlib.sha256(logical[:copied]).hexdigest(),descriptor=bytes(m.get(0x800823c8+i,1)for i in range(32)).hex(),count=m.get(0x80072528+0x5b60),native_CD_reads=read,instructions=m.executed.count,SPU_boundaries=[x for x in calls if x[0]in ('0x80043780','0x80043f28')],consumer_v0=m.r[2],callee_registers=[hex(x)for x in m.r[16:31]],BIOS_memcpy_calls=sum(x[0]=='0xa0'for x in calls))
 def test_replacement_profile_same_native_consumers(self):
  folder=self.root/'private/candidates/music-integration-20261027'
  if not folder.exists():self.skipTest('private replacement candidate absent')
  original_boot=self.boot;original_image=self.image;original_layout=self.layout;original_cat=self.cat;original_dirs=self.dirs;original_entries=self.entries
  original_kept={}
  for f,i in [(12,20),(13,32)]:
   o,n=struct.unpack_from('<II',self.boot,2048+(0x800863ec if f==12 else 0x80086568)-0x80030000+i*8);original_kept[(f,i)]=self.raw(f,o,n)[o%2048:o%2048+n]
  try:
   profile=json.loads((folder/'music_profile.json').read_text());contract=json.loads((folder/'contract.json').read_text());self.boot=(folder/'SLPS_005.50').read_bytes()
   self.assertEqual(hashlib.sha256(self.boot).hexdigest(),contract['target_sha256']);self.assertEqual(len(self.boot),len(original_boot))
   table_spans=[(2048+t-0x80030000,2048+t-0x80030000+47*8)for t in (0x800863ec,0x80086568)]
   diffs=[i for i,(a,b)in enumerate(zip(original_boot,self.boot))if a!=b]
   self.assertIn(0x22f0,diffs);self.assertEqual((original_boot[0x22f0],self.boot[0x22f0]),(2,8))
   self.assertTrue(all(i==0x22f0 or any(lo<=i<hi for lo,hi in table_spans)for i in diffs))
   self.image=(folder/'NEWCORE.BIN').read_bytes();self.layout=json.loads((folder/'manifest.json').read_text());self.assertEqual(hashlib.sha256(self.image).hexdigest(),self.layout['image_sha256']);self.assertEqual(self.layout['image_sha256'],contract['aux_sha256'])
   self.cat=[tuple(x)for x in profile['catalog']];self.dirs={int(k):tuple(v)for k,v in profile['directory_words'].items()};self.assertEqual(len(set(self.cat)),93)
   self.entries={name:dict(lba=v['lba'],size=v['bytes'])for name,v in profile['files'].items()};self.replacement_archives={}
   for file,name in [(12,'BGM_SEQ.BIN'),(13,'BGM_VAB.BIN')]:
    data=(folder/name).read_bytes();self.assertEqual(hashlib.sha256(data).hexdigest(),profile['files'][name]['sha256']);self.assertEqual(len(data),profile['files'][name]['bytes']);self.replacement_archives[file]=data
   for f,i in original_kept:
    o,n=struct.unpack_from('<II',self.boot,2048+(0x800863ec if f==12 else 0x80086568)-0x80030000+i*8);self.assertEqual(self.replacement_archives[f][o:o+n],original_kept[(f,i)])
   cases=[]
   for file,index in [(12,24),(13,24),(12,34),(13,34),(12,20),(13,32)]:
    baseline=self.run_consumer(self.machine(False),file,index);candidate=self.machine(True);cold=self.run_consumer(candidate,file,index);warm=self.run_consumer(candidate,file,index)
    self.assertEqual([baseline['native_CD_reads'],cold['native_CD_reads'],warm['native_CD_reads']],[1,1,0])
    for field in ('return_pointer','consumer_bytes','consumer_sha256','descriptor','count','SPU_boundaries','BIOS_memcpy_calls','consumer_v0','callee_registers'):
     self.assertEqual(baseline[field],cold[field],field);self.assertEqual(baseline[field],warm[field],field)
    cases.append(dict(baseline_uncached=baseline,cold=cold,warm=warm))
   report=dict(status='PASS_REPLACEMENT_PROFILE_BOUNDED_NATIVE_CONSUMERS',cases=cases,target_sha256=contract['target_sha256'],image_sha256=self.layout['image_sha256'],script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),unique_catalog_tuples=93,target_changed_bytes=len(diffs),target_changes_only_MEM8_and_two_47row_tables=True,nonreplacement_FF14_SEQ_FF20_VAB_full_logical_bytes_unchanged=True,directory_words=profile['directory_words'],files=profile['files'],limits=['Original uncached means original read/consumer instructions on the same replacement profile, not original music files.','Identical CD SDK, BIOS memcpy A0/2A and SPU43780/43F28 stubs as original-profile test; no extra stub.','Native partialreader BCD LBA must match replacement file LBA plus sector offset.','No physical CD/SPU/audio/loop/timing success demonstrated.'])
   (self.root/'private/research/battle/NEW_MUSIC_REPLACEMENT_NATIVE_CONSUMER_CHECKS.json').write_text(json.dumps(report,indent=2)+'\n')
  finally:
   self.boot=original_boot;self.image=original_image;self.layout=original_layout;self.cat=original_cat;self.dirs=original_dirs;self.entries=original_entries
   if hasattr(self,'replacement_archives'):del self.replacement_archives
 def test_unaligned_merge_machine_against_byte_oracle(self):
  for offset in range(4):
   # lwl t0,3(a0); lwr t0,0(a0); nop; swl/swr to independently unaligned dst.
   code={0x1000:(34<<26)|(4<<21)|(8<<16)|3,0x1004:(38<<26)|(4<<21)|(8<<16),0x1008:0,0x100c:(42<<26)|(5<<21)|(8<<16)|3,0x1010:(46<<26)|(5<<21)|(8<<16)}
   m=MergeMachine(code,0x1000,[0]*32);m.r[4]=0x2000+offset;m.r[5]=0x3000+(3-offset)
   for i in range(12):m.put(0x2000+i,17+i,1);m.put(0x3000+i,0xcc,1)
   for _ in range(5):m.step()
   self.assertEqual(m.r[8],int.from_bytes(bytes(range(17+offset,21+offset)),'little'))
   self.assertEqual(bytes(m.get(m.r[5]+i,1)for i in range(4)),bytes(range(17+offset,21+offset)))
   self.assertTrue(all(m.get(0x3000+i,1)==0xcc for i in range(12)if not m.r[5]<=0x3000+i<m.r[5]+4))
 def test_original_cold_warm_same_native_consumers(self):
  results=[]
  for file,index in [(12,24),(13,24),(12,20),(13,32)]:
   original=self.run_consumer(self.machine(False),file,index);candidate=self.machine(True);cold=self.run_consumer(candidate,file,index);warm=self.run_consumer(candidate,file,index)
   self.assertEqual([original['native_CD_reads'],cold['native_CD_reads'],warm['native_CD_reads']],[1,1,0])
   for field in ('return_pointer','consumer_bytes','consumer_sha256','descriptor','count','SPU_boundaries','BIOS_memcpy_calls','consumer_v0','callee_registers'):
    self.assertEqual(original[field],cold[field],field);self.assertEqual(original[field],warm[field],field)
   results.append(dict(original=original,cold=cold,warm=warm))
  out=self.root/'private/research/battle/NEW_MUSIC_NATIVE_CONSUMER_CHECKS.json';out.write_text(json.dumps(dict(status='PASS_BOUNDED_NATIVE_CONSUMERS',cases=results,image_sha256=self.layout['image_sha256'],script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),limits=['CD SDK transfer/readsync and BIOS memcpy A0/2A are explicit stubs.','SPU43780/43F28 return modeled bank3; no transfer/audio completion executed.','Native32A8C/32C08/32DA0, consumer descriptor/header instructions and generated cache helpers executed.','Not real hardware, music playback, global IRQ race or timing proof.']),indent=2)+'\n')
if __name__=='__main__':unittest.main()
