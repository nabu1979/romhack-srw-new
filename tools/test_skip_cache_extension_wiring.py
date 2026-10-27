# SPDX-License-Identifier: MIT
"""Native wiring/init with BIOS and CRC boundaries explicit; no hardware claim."""
import hashlib,json,unittest,zlib,sys
from pathlib import Path
from collections import defaultdict
from native_mips import words
from test_map_postdecode_hook import HiLoMachine
import resident_loader as loader
import skip_cache_extension as e
import skip_component_layout as layout
import skip_single_press_v2 as old
from skip_core import IP,OPCODE,OVERLAY
ROOT=Path(__file__).resolve().parents[1]

class ExtensionWiringTests(unittest.TestCase):
 @staticmethod
 def source_hashes():
  paths={Path(m.__file__).resolve()for m in tuple(sys.modules.values())if getattr(m,'__file__',None)and str(m.__file__).endswith('.py')}
  return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(paths)if p.is_relative_to(ROOT/'tools')}
 @classmethod
 def setUpClass(cls):
  e.generate() # Load all helper modules before the immutable snapshot.
  cls.source_before=cls.source_hashes()
 @classmethod
 def tearDownClass(cls):
  assert cls.source_hashes()==cls.source_before,'Source changed during finite audit'
  print('extension wiring source hashes',json.dumps(cls.source_before,sort_keys=True))
 def test_root_restore_actual_bridges(self):
  image,m=e.generate();legacy=m['legacy_layout'];c=legacy['components'];rows=[]
  code=words(image[:65536],layout.CODE);code.update(words(image[65536:],e.BASE))
  for name in ('root','restore'):
   for busy in (0,1):
    def run(extended):
     entry=m[name+'_entry']if extended else c['postcommit_dispatch']['labels'][name]
     x=HiLoMachine(code,entry);x.memory=defaultdict(int)
     x.r=[0x13570000+i*17 for i in range(32)];x.r[0]=0;x.r[29]=0x801ff000;x.r[31]=0x800B1234
     x.hi=0xfa123456;x.lo=0xab789abc
     for p,v in [(IP,0x80118000),(OPCODE,0x22),(OVERLAY,1),(legacy['ready_address'],1),
         (legacy['map_epoch_address'],11),(0x8007253C,0x80072540),(old.STATE+old.GEN,7),
         (e.CACHE,1),(e.CACHE+4,busy),(e.GUARD,0x12345),(legacy['addresses']['asset_cache'],1)]:x.put(p,v)
     for p in range(e.PAYLOAD,e.END,4):x.put(p,p^0x27182818)
     x.writes=[];stop=old.HOOKS[name][0]+8
     for _ in range(5000):
      if x.pc==stop:break
      x.step()
     else:raise AssertionError('bridge budget')
     return x
    a,b=run(False),run(True)
    self.assertEqual((a.r,a.hi,a.lo,a.pending_load),(b.r,b.hi,b.lo,b.pending_load))
    self.assertTrue(all(a.memory[p]==b.memory[p]for p in set(a.memory)|set(b.memory)
       if not(0x801fee00<=p<0x801ff000 or e.CACHE<=p<e.CACHE+4)))
    self.assertEqual(b.get(e.CACHE),0);self.assertEqual(b.get(e.CACHE+4),busy)
    self.assertEqual(b.get(old.STATE+old.GEN),8);self.assertEqual(b.get(legacy['map_epoch_address']),11)
    self.assertEqual(b.get(e.GUARD),0x12345)
    self.assertFalse(any(e.PAYLOAD<=p<e.END for p,n,v in b.writes));self.assertFalse(b.load_hazards)
    self.assertEqual(b.executed.count(m['extension_components']['bom_raw_cache']['labels']['reset']),1)
    rows.append(dict(hook=name,busy=busy,GEN=8,epoch=11,instructions=[len(a.executed),len(b.executed)]))
  print('extension reset wiring',json.dumps(dict(image_sha256=m['image_sha256'],cases=rows)))

 def test_actual_scatter_loader_and_native_cold_init(self):
  bp=ROOT/'private/inputs/main/identity/BOOT.bin';mp=ROOT/'private/research/battle/main_MAP.decompressed'
  if not bp.exists()or not mp.exists():self.skipTest('private original absent')
  original=bp.read_bytes();target=bytearray(original);target[0x22f0]=8;target=bytes(target)
  image,c,m=e.contract(original,target,mp.read_bytes());g=loader.generate(c)
  code={r['pc']:r['word']for r in g['rows']};code.update(words(image[:65536],layout.CODE));code.update(words(image[65536:],e.BASE))
  class AliasCPU(HiLoMachine):
   def canonical(self,a):return a-0x20000000 if 0xa0000000<=a<0xa0800000 else a
   def get(self,a,size=4):return super().get(self.canonical(a),size)
   def put(self,a,v,size=4):return super().put(self.canonical(a),v,size)
  x=AliasCPU(code,loader.BASE);x.memory=defaultdict(int)
  x.r=[0x12340000+i for i in range(32)];x.r[0]=0;x.r[29]=0x801fff00;x.r[31]=0x80002000;initial=x.r[:]
  x.memory.update({loader.STAGING+i:b for i,b in enumerate(g['exe'][2048:])})
  for lo,hi in [(layout.CODE_END,layout.END),(e.META,e.END)]:
   for p in range(lo,hi,4):x.put(p,0xa5a5a5a5)
  files={'cdrom:\\SLPS_005.50;1':target,'cdrom:\\NEWCORE.BIN;1':image};fd={};irq=1;flush=0;init=0;steps=0;reads=[]
  patch_addresses={p[0]for p in c['patches']};init_start=None;init_end=None
  while x.pc!=c['entry']:
   steps+=1;self.assertLess(steps,1600000)
   if x.pc==m['init_entry']:
    init+=1;init_start=len(x.writes)
    self.assertEqual(flush,1);self.assertEqual(irq,0)
    self.assertFalse(any(p in patch_addresses for p,n,v in x.writes))
    self.assertEqual(bytes(x.get(layout.CODE+i,1)for i in range(65536)),image[:65536])
    self.assertEqual(bytes(x.get(e.BASE+i,1)for i in range(e.CAPACITY)),image[65536:])
   if x.pc==g['labels']['state_init_done']:init_end=len(x.writes)
   if x.pc in (0xa0,0xb0,g['labels']['crc32']):
    self.assertIsNone(x.pending_load);ra=x.r[31];a0,a1,a2=x.r[4:7];v=0
    if x.pc==g['labels']['crc32']:v=zlib.crc32(bytes(x.get(a0+i,1)for i in range(a1)))
    elif x.pc==0xa0:
     if x.r[9]==0x44:flush+=1
     else:self.assertEqual(x.r[9],0x9f);self.assertEqual(a0,8)
    else:
     self.assertEqual(irq,1)
     if x.r[9]==0x32:
      name='';p=a0
      while x.get(p,1):name+=chr(x.get(p,1));p+=1
      self.assertIn(name,files);v=len(fd)+3;fd[v]=[name,0]
     elif x.r[9]==0x34:
      name,pos=fd[a0];blob=files[name][pos:pos+a2];self.assertLessEqual(a1+a2,0x80200000)
      if 'NEWCORE' in name:self.assertEqual(a1,loader.STAGING);self.assertLessEqual(a2,32768);reads.append([pos,a2])
      for i,b in enumerate(blob):x.put(a1+i,b,1)
      fd[a0][1]+=len(blob);v=len(blob)
     else:self.assertEqual(x.r[9],0x36);del fd[a0]
    for r in [1,*range(2,16),24,25]:x.r[r]=0xcafe0000+r
    x.r[2]=v&0xffffffff;x.r[31]=ra;x.pc=ra;x.next_pc=ra+4
   elif x.code[x.pc]==12:
    if x.r[4]==1:x.r[2]=irq;irq=0
    else:self.assertEqual(x.r[4],2);irq=1
    x.pc=x.next_pc;x.next_pc+=4
   else:x.step()
  self.assertEqual(init,1);self.assertEqual(flush,2);self.assertEqual(irq,1);self.assertFalse(fd);self.assertFalse(x.load_hazards)
  self.assertEqual(reads,[[0,32768],[32768,32768],[65536,8192]])
  self.assertTrue(all(x.r[loader.R[r]]==initial[loader.R[r]]for r in loader.PRESERVE+['sp']))
  self.assertEqual(bytes(x.get(e.BASE+i,1)for i in range(e.CAPACITY)),image[65536:])
  self.assertEqual(bytes(x.get(layout.CODE+i,1)for i in range(65536)),image[:65536])
  self.assertTrue(all(x.get(p)==0 for p in range(e.META,e.END,4)))
  self.assertEqual(x.get(layout.ADDR['postdecode']),0x4d504831)
  self.assertTrue(all(x.get(p)==after for p,before,after in c['patches']))
  self.assertEqual(len([1 for p,n,v in x.writes if p in patch_addresses]),14)
  self.assertIsNotNone(init_start);self.assertIsNotNone(init_end)
  self.assertTrue(all(layout.CODE_END<=p<layout.END or e.META<=p<e.END or 0x801ff000<=p<0x801fff00
      for p,n,v in x.writes[init_start:init_end]))
  print('actual scatter loader + native init',json.dumps(dict(image_sha256=m['image_sha256'],instructions=steps,
      init_instructions=sum(e.BASE<=p<e.BASE+e.CAPACITY or layout.CODE<=p<layout.CODE_END for p in x.executed),
      reads=reads,patches=14,flushes=flush,BIOS_and_wrapper_CRC_stubbed=True,init_stubbed=False)))

if __name__=='__main__':unittest.main()
