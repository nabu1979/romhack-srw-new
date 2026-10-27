# SPDX-License-Identifier: MIT
"""Generated candidate final-poll/receipt/contract checks, not live IRQ input."""
import json,unittest,copy
from pathlib import Path
from native_mips import words
from test_map_postdecode_hook import HiLoMachine as Machine
from resident_loader import sha
from test_player_decision_boundary import BOOT,MAP
import early_input_extension as ext
import early_confirmation_owner as own
import mapped_final_prompt_adapter as adapter
import skip_single_press_v2 as old
from skip_core import IP,OPCODE,DEPTH,STACK,OVERLAY
PROFILE=BOOT.parents[2]/'../candidates/integrated-v010-20261027/music_profile.json'
PROFILE=Path(__file__).resolve().parents[1]/'private/candidates/integrated-v010-20261027/music_profile.json'
RET=0x81234560

@unittest.skipUnless(BOOT.is_file()and MAP.is_file()and PROFILE.is_file(),'private original/profile required')
class IntegrationTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.boot=BOOT.read_bytes();cls.mp=MAP.read_bytes();p=json.loads(PROFILE.read_text());cls.p=p
  cls.image,cls.layout=ext.generate(p['catalog'],{int(k):v for k,v in p['directory_words'].items()},p['revision'])
  cls.code=words(cls.boot[2048:],0x80030000);cls.code.update(words(cls.mp,0x80116370))
  for e in cls.layout['scatter_manifest']['code_extents']:cls.code.update(words(cls.image[e['file_offset']:e['file_offset']+e['size']],e['destination']))
 def machine(self,top=0x801165B3):
  m=Machine(self.code,0);m.memory.update({0x80030000+i:v for i,v in enumerate(self.boot[2048:])});m.memory.update({0x80116370+i:v for i,v in enumerate(self.mp)})
  for lo,hi in ((0x80210000,0x80213000),(ext.STATE,ext.END)):
   for k in range(lo,hi):m.memory[k]=0
  for p,v in [(ext.INSTALLED,1),(0x80211A04,1),(0x80211A0C,4),(0x80211000,7),(old.STATE+old.GEN,7),(own.ROOT_FIELD,0x80072540),(OVERLAY,1),(DEPTH,2),(STACK,0x80116000),(STACK+4,top),(IP,0x80117317),(OPCODE,0x0F),(own.PAD,0xFFFFFFFF)]:m.put(p,v)
  # Execute source-backed original input initializer to populate all20 logical mappings.
  self.call(m,0x800DCC54)
  return m
 def execute(self,m,stop,budget=100000):
  for _ in range(budget):
   if m.pc==stop:return
   m.step()
  self.fail('budget '+hex(m.pc))
 def call(self,m,entry):
  m.r=[0]*32;m.r[29]=0x801FF000;m.r[31]=RET;m.pc=entry;m.next_pc=entry+4;self.execute(m,RET);self.assertFalse(m.load_hazards);return m.r[2]
 def ownercall(self,m,name):return self.call(m,self.layout['components']['owner']['labels'][name])
 def prepare(self,m,button):
  self.assertEqual(self.ownercall(m,'observe'),1)
  m.put(DEPTH,3);m.put(STACK+8,0x80117319);m.put(IP,0x80074223);m.put(OPCODE,0x0F)
  m.put(own.PAD,~button&0xFFFFFFFF);self.assertEqual(self.ownercall(m,'sample'),button)
  m.put(own.PAD,0xFFFFFFFF);self.ownercall(m,'sample')
 def final(self,m):
  m.put(DEPTH,2);m.put(IP,0x8011731F);m.put(OPCODE,0x2A)
  m.r=[0x12340000+i for i in range(32)];m.r[0]=0;m.r[29]=0x801FF000;m.r[31]=RET;m.r[2]=1;m.r[3]=0;m.r[4]=0;m.r[6]=1
  for off,r in [(24,31),(20,17),(16,16)]:m.put(m.r[29]+off,m.r[r])
  e=self.layout['components']['hooks']['labels']['player'];m.pc=e;m.next_pc=e+4;self.execute(m,RET);self.assertFalse(m.load_hazards);return m.r[2]
 def test_queued_square_real_native_decision_and_existing_receipt(self):
  for top in (0x801165B3,0x801171CD):
   m=self.machine(top);self.prepare(m,0x80);self.assertEqual(self.final(m),0x5000)
   self.assertEqual(m.get(0x80211000+adapter.EVENT),adapter.PLAYER)
   m.put(IP,0x80117332);m.put(OPCODE,5)
   e=self.layout['components']['hooks']['labels']['dispatch'];m.r[29]=0x801FF000;m.pc=e;m.next_pc=e+4
   self.execute(m,old.HOOKS['dispatch'][0]+8)
   self.assertEqual(m.get(old.STATE+old.VALID),1);self.assertEqual(m.get(old.STATE+old.KIND),2);self.assertEqual(m.get(old.STATE+old.STAGE),1)
   self.assertEqual(m.get(old.STATE+old.REQUEST_GEN),7);self.assertFalse(m.load_hazards)
 def test_circle_and_cancel_use_original_results_not_skip(self):
  for button,expected in [(0x20,0x5000),(0x40,0x5002)]:
   m=self.machine();self.prepare(m,button);self.assertEqual(self.final(m),expected)
   self.assertEqual(m.get(0x80211000+adapter.EVENT),0);self.assertEqual(m.get(ext.OWNER+own.ACTIVE),0)
 def test_cancel_after_square_and_stale_owner_do_not_skip(self):
  m=self.machine();self.prepare(m,0x80);m.put(own.PAD,~0x40&0xFFFFFFFF);self.ownercall(m,'sample');m.put(own.PAD,0xFFFFFFFF)
  self.assertEqual(self.final(m),0x5002);self.assertEqual(m.get(0x80211000+adapter.EVENT),0)
  m=self.machine();self.prepare(m,0x80);m.put(own.ROOT_FIELD,0x8007403A)
  self.assertEqual(self.final(m),0x5004);self.assertEqual(m.get(0x80211000+adapter.EVENT),0)
 def test_native_cd_wait_loop_captures_before_external_completion(self):
  # BIOS VSync/TestEvent and pad IRQ writes are explicit model boundaries.
  # The original wait branches, returns and worker scheduling run unchanged.
  for kind in ('cd',):
   m=self.machine();self.assertEqual(self.ownercall(m,'observe'),1)
   m.put(DEPTH,3);m.put(STACK+8,0x80117319);m.put(IP,0x80074223);m.put(OPCODE,0x0F)
   for site,pre,patched in ext.patches(self.layout):m.code[site]=patched
   m.r=[0]*32;m.r[29]=0x801FE000;m.r[31]=RET
   if kind=='cd':
    m.pc=0x8004C5A4;m.put(0x8005BBFC,0,1);m.put(0x8005A7A2,0,2);service=0x8004A84C;stop=RET
   else:
    m.pc=0x80034268;m.put(0x80059E84,0);m.put(0x80059E28,0);m.put(0x80059ED8,0xABC);service=0x8005750C;stop=0x80034278
   m.next_pc=m.pc+4;ticks=0;captured_before_done=False
   for _ in range(150000):
    if m.pc==stop:break
    if m.pc==service:
     self.assertIsNone(m.pending_load);ticks+=1
     if ticks==2:m.put(own.PAD,~0x80&0xFFFFFFFF)
     if ticks==3:m.put(own.PAD,0xFFFFFFFF)
     if ticks<6 and m.get(ext.STATE+12)==0x80:captured_before_done=True
     if kind=='cd':
      self.assertEqual(m.r[4],0xFFFFFFFF)
      if ticks==6:m.put(0x8005BBFC,2,1)
      m.r[2]=ticks
     else:
      self.assertEqual(m.r[4],0xABC);m.r[2]=int(ticks>=6)
     m.pc=m.r[31];m.next_pc=m.pc+4
    else:m.step()
   else:self.fail(kind+' wait budget')
   self.assertEqual(ticks,6);self.assertTrue(captured_before_done)
   self.assertEqual(m.get(ext.STATE+12),0x80);self.assertFalse(m.load_hazards)
   if kind=='cd':self.assertEqual(m.r[2],2)
   self.assertEqual(self.final(m),0x5000)

 def test_actual_frame_input_and_child_spu_poll_keep_early_press(self):
  m=self.machine();self.assertEqual(self.ownercall(m,'observe'),1)
  m.put(DEPTH,3);m.put(STACK+8,0x80117319);m.put(IP,0x80074240);m.put(OPCODE,0x0F)
  for site,pre,patched in ext.patches(self.layout):m.code[site]=patched
  m.put(0x80059E84,0);m.put(0x80059E28,0);m.put(0x80059ED8,0xABC)
  for frame,held in enumerate((0,0x80,0,0,0,0)):
   m.put(own.PAD,~held&0xFFFFFFFF);m.r=[0]*32;m.r[29]=0x801FE000;m.r[31]=RET
   m.pc=0x80031F64;m.next_pc=m.pc+4
   for _ in range(20000):
    if m.pc==0x80031FCC:break
    if m.pc==0xB0:
     self.assertEqual(m.r[9],0x16);self.assertIsNone(m.pending_load)
     # BIOS PAD_dr is a boundary; test supplies its current destination value.
     m.r[2]=~held&0xFFFFFFFF;m.pc=m.r[31];m.next_pc=m.pc+4
    else:m.step()
   else:self.fail('frame input budget')
   m.r[31]=RET;m.pc=0x800C0BD0;m.next_pc=m.pc+4;event_calls=0
   for _ in range(20000):
    if m.pc==RET:break
    if m.pc==0x8005750C:
     event_calls+=1;self.assertEqual(m.r[4],0xABC);m.r[2]=int(frame==5);m.pc=m.r[31];m.next_pc=m.pc+4
    else:m.step()
   else:self.fail('SPU handler did not yield')
   self.assertEqual(event_calls,1);self.assertEqual(m.r[2],0xD001 if frame==5 else 0)
   if frame>=1:self.assertEqual(m.get(ext.STATE+12),0x80)
  self.assertFalse(m.load_hazards);self.assertEqual(self.final(m),0x5000)

 def test_typed_loader_contract_rejects_unrelated_changes(self):
  import resident_loader as loader
  olddir=PROFILE.parent;p=self.p
  image,c,_=ext.contract(self.boot,(olddir/'SLPS_005.50').read_bytes(),self.mp,p['catalog'],{int(k):v for k,v in p['directory_words'].items()},p['revision'],json.loads((olddir/'target_profile.json').read_text()))
  self.assertEqual(image,self.image);ext.validate_loader(c)
  for change in ('hook','metadata','reader','initializer','shortchunk'):
   bad=copy.deepcopy(c)
   if change=='hook':bad['patches'][0]=list(bad['patches'][0]);bad['patches'][0][2]^=4
   elif change=='metadata':bad['data_ranges'][1]=list(bad['data_ranges'][1]);bad['data_ranges'][1][1]+=4
   elif change=='reader':bad['music_reader_entry']+=4
   elif change=='initializer':bad['init_entry']+=4
   else:bad['chunks'][-1]['size']-=4
   with self.assertRaises((ValueError,AssertionError)):ext.validate_loader(bad)
  oldc=json.loads((olddir/'contract.json').read_text())
  self.assertEqual(loader.generate(oldc)['exe'],(olddir/'NEWBOOT.EXE').read_bytes())

 def test_exact_old_bytes_padded_size_disjoint_and_hook_preimages(self):
  old=(PROFILE.parent/'NEWCORE.BIN').read_bytes();n=self.layout['old_executable_bytes_preserved']
  self.assertEqual(self.image[:n],old[:n]);self.assertEqual(self.image[:65536],old[:65536])
  self.assertEqual(len(self.image)%2048,0);self.assertLessEqual(self.layout['extension_stored_bytes'],0x4000)
  for p,pre,value in ext.patches(self.layout):self.assertEqual(self.code[p],pre,hex(p))
  self.assertEqual(len(ext.patches(self.layout)),19)

if __name__=='__main__':unittest.main()
