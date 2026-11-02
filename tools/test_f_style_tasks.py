# SPDX-License-Identifier: MIT
"""Native-instruction task/script tests. GPU/timing are not gameplay proofs."""
import unittest
import struct
from native_mips import words
import f_style_tasks as f
import f_style_scripts as s
import test_map_task_driver as old
from test_map_display_scripts import ArithmeticMachine
SHOW,HIDE=0x81230000,0x81230004
RUNNER_REPORT=[]

class BuilderTests(unittest.TestCase):
 def test_scripts_and_sequencer_single_combined_stage(self):
  blob,a=s.generate(0x805b4000,0x805b5000)
  self.assertEqual(blob,s.generate(0x805b4000,0x805b5000)[0])
  for off,origin,label in a.fix:self.assertEqual(origin+struct.unpack_from('<h',blob,off)[0],a.labels[label])
  self.assertEqual(s.BOUNCE,(-48,-40,-24,24,40,48,-40,-24,24,40))
  b,x,_=f.sequencer(0x805b0000,0x805b1000,0x805b2000)
  oldblob,_,_=f.sequence.generate(0x805b0000,0x805b1000,0x805b2000)
  self.assertEqual(sum(b[i:i+4]!=oldblob[i:i+4]for i in range(0,len(b),4)),1)

@unittest.skipUnless(old.BOOT.is_file() and old.MAP.is_file(),'private originals unavailable')
class NativeTests(unittest.TestCase):
 def fixture(self):
  m,_,_,c=old.NativeDriverTests.fixture(self)
  blob,a,script,sa,meta=f.generate(**c,extra=c['state']+0x100,palette_show=SHOW,palette_hide=HIDE)
  m.code.update(words(blob,c['base']));m.memory.update({c['scripts']+i:b for i,b in enumerate(script)})
  for off in range(24):m.put(c['state']+0x100+off,0,1)
  for op,entry in meta['hook_entries'].items():m.put(f.TABLE+op*4,entry)
  for lo,n in [(0x805f1000,1024),(0x805f2000,2048),(0x805f3000,2048),(0x800FEB38,96)]:
   for i in range(n):m.put(lo+i,0,1)
  for addr,val in ((0x801160F8,0x805f2000),(0x801160FC,0x805f3000),(0x80116178,0x805f1000),(0x800851AC,11),(0x800851B0,0x805f2000),(0x801028B4,0x805f4000)):
   m.put(addr,val)
  for i in range(3):m.put(0x80080DB0+i,0,1)
  m.put(0x801028B0,1,1);m.put(0x805f4000+2*0x144,1000<<13);m.put(0x805f4000+2*0x144+4,2000)
  m.put(0x800FDC14,77,1);m.put(0x800FDC18,88);m.put(0x801598AC,99,1)
  for i in range(7):m.put(0x80159B80+i,100+i,1)
  self.calls=[]
  return m,a,sa,c,meta
 def run_native(self,m,stop,budget=200000):
  for _ in range(budget):
   if m.pc==stop:return
   if m.pc in (SHOW,HIDE):
    self.calls.append(m.pc);m.pc=m.r[31];m.next_pc=m.pc+4
   elif m.pc==0xa0:
    if m.r[9]==0x2b:
     for i in range(m.r[6]):m.put(m.r[4]+i,m.r[5]&255,1)
     m.r[2]=m.r[4]
    elif m.r[9]==0x1b:
     n=0
     while m.get(m.r[4]+n,1):n+=1
     m.r[2]=n
    else:raise AssertionError(hex(m.r[9]))
    m.pc=m.r[31];m.next_pc=m.pc+4
   else:m.step()
  self.fail('budget '+hex(m.pc))
 def invoke(self,m,entry,*args):
  m.pc=entry;m.next_pc=entry+4;m.r[31]=old.STOP
  for i,v in enumerate(args):m.r[4+i]=v&0xffffffff
  self.run_native(m,old.STOP);return m.r[2]
 def test_fixed_point_move(self):
  m,a,sa,c,meta=self.fixture();ptr=sa.labels['digit'];slot=c['pool']+8192
  m.put(c['state'],1);m.put(c['state']+12,old.TOKEN)
  m.put(ptr,0xffd8,2);m.put(ptr+2,0x50,2);m.put(slot+0x14,100<<8);m.put(slot+0x18,40<<8)
  self.assertEqual(self.invoke(m,a.labels['move'],slot,ptr,0),ptr+4)
  self.assertEqual(m.get(slot+0x14),(100<<8)-640);self.assertEqual(m.get(slot+0x18),(40<<8)+1280)
 def test_fallback_preserves_all_registers_to_original_handler(self):
  for op,native in list(f.NATIVE.items())+[(31,0x800f5b6c)]:
   for failure in ('foreign_script','inactive','foreign_pool','owner_changed'):
    m,a,sa,c,meta=self.fixture();m.put(c['state'],1);m.put(c['state']+12,old.TOKEN)
    m.r[4]=c['pool']+8192;m.r[5]=sa.labels['digit'];m.r[6]=1
    if failure=='foreign_script':m.r[5]=0x80110000
    elif failure=='inactive':m.put(c['state'],0)
    elif failure=='foreign_pool':m.r[4]=c['pool']-256
    else:m.put(c['lease_state']+4,old.TOKEN+1)
    m.r[31]=old.STOP;before=list(m.r);entry=meta['hook_entries'][op]
    m.pc=entry;m.next_pc=entry+4;self.run_native(m,native)
    self.assertEqual(m.r,before);self.assertFalse(m.load_hazards)
 def test_native_combined_runner_signal_order_and_retirement(self):
  for kind,damage in ((0,250),(0,1),(0,1000),(0,131071),(0,0),(3,0)):
   with self.subTest(kind=kind,damage=damage):
    m,a,sa,c,meta=self.fixture();shared=[(0x800FDC14,1),(0x800FDC18,4),(0x801598AC,1)]+[(0x80159B80+i,1)for i in range(7)]
    if damage==131071:
     m.put(0x805f4000+2*0x144,131071<<13);m.put(0x805f4000+2*0x144+4,131071)
    before=[m.get(p,n)for p,n in shared]
    self.assertEqual(self.invoke(m,a.labels['start'],old.TOKEN,kind,2,-damage),1)
    phases=[];maxlive=0;result=None
    for step in range(300):
     m.pc=0x800E8E18;m.next_pc=m.pc+4;self.run_native(m,0x800E9150)
     maxlive=max(maxlive,sum(bool(m.get(c['pool']+256*i+4)&1)for i in range(96)))
     phases.append(m.get(meta['extra']))
     result=self.invoke(m,a.labels['poll'],old.TOKEN)
     self.assertEqual([m.get(p,n)for p,n in shared],before)
     if result!=1:break
    self.assertEqual(result,2);self.assertLessEqual(maxlive,14)
    self.assertEqual(m.get(c['state']),0);self.assertEqual(m.get(c['state']+12),0)
    self.assertIn(4,phases);self.assertEqual(self.calls[-1],HIDE)
    if damage:self.assertIn(1,phases);self.assertIn(2,phases);self.assertIn(3,phases);self.assertEqual(self.calls,[SHOW,HIDE])
    elif kind==0:self.assertNotIn(1,phases);self.assertNotIn(2,phases)
    RUNNER_REPORT.append(dict(kind=kind,damage=damage,controller_steps=step+1,max_live=maxlive,phases=sorted(set(phases))))
    self.assertFalse(m.load_hazards)



class CombinedLifecycleTests(unittest.TestCase):
 def test_integrated_display_lease_retirement_and_native_commit(self):
  self.run_case('hit',[(0x40870,250)],[0])
 def test_integrated_miss(self):self.run_case('miss',[(0x40070,0)],[3])
 def test_integrated_zero_damage(self):self.run_case('zero',[(0x40870,0)],[0])
 def test_integrated_lethal_no_counter(self):self.run_case('lethal_no_counter',[(0x40c70,1200)],[0])
 def test_integrated_two_records(self):self.run_case('two_records',[(0x870,100),(0x40870,70)],[0,0])
 def test_integrated_counter_no_audio_child(self):self.run_case('counter_no_audio_child',[(0x40870,250)],[0],counter=True)
 def run_case(self,name,records,kinds,counter=False):
  from pathlib import Path
  import json
  import f_style_integration as integration
  import f_style_assets as assets
  import test_full_skip_lifecycle as live
  private=Path('/tmp/shin-v013/private')
  effect=Path('/workspace/shared/f-display-private/EFFECT.BIN')
  if not private.is_dir() or not effect.is_file():self.skipTest('private adopted profiles/F source unavailable')
  image,contract,report=integration.generate(live.BOOT.read_bytes(),(private/'SLPS_005.50_1').read_bytes(),live.MAP.read_bytes(),json.loads((private/'music_profile.json').read_text()),json.loads((private/'window_profile.json').read_text()),assets.extract(effect.read_bytes()))
  fixture=live.Lifecycle(records,counter=counter,prompt_active=not counter);m=fixture.m
  # Declared initialized/sealed93 boundary, not a substitute for loader tests.
  scatter=contract['scatter_manifest']
  for extent in scatter['code_extents']:
   data=image[extent['file_offset']:extent['file_offset']+extent['size']];base=extent['destination']
   m.code.update(words(data,base));m.memory.update({base+i:b for i,b in enumerate(data)})
  for p in range(0x80280000,0x80290000):m.put(p,0,1)
  for address,before,after in report['display']['boot_hooks']:
   self.assertEqual(m.get(address),before);m.put(address,after)
  fixture.components['task_driver']['labels']['start']=report['display']['entries']['start']
  frames=fixture.run()
  self.assertEqual(fixture.task_kinds,kinds);self.assertEqual(fixture.events,['backup','upload','restore'])
  self.assertEqual(fixture.vram,fixture.original_vram)
  self.assertEqual(fixture.capture(0x80069504,24576),fixture.original_pool)
  for p,n,_ in live.FIELDS:self.assertEqual(fixture.capture(p,n),fixture.original_fields[p],hex(p))
  self.assertEqual(m.executed.count(0x80141FB4),0)
  result=fixture.continue_to_commit();self.assertEqual(m.executed.count(0x80141FB4),1)
  self.assertFalse(m.load_hazards)
  print('F combined lifecycle',name,frames,'model frames; native commit once',result,flush=True)

if __name__=='__main__':unittest.main()
