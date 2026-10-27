"""Private finite source-candidate scheduling regression; not runtime acceptance.

Captured native game state is retained, but every candidate-owned byte is cold
initialized. Only an explicitly imported already-sealed receipt and MAP-ready
boundary are supplied; master/controller/lease/transaction/asset state is rebuilt.
No media, production sources, queue cancellation or forced completion is emitted.
"""
from pathlib import Path
import importlib.util, hashlib, json, struct, sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'tools'))
old_path=ROOT/'private/research/battle/audit_v004_gpu_schedule.py'
spec=importlib.util.spec_from_file_location('prior_schedule_model',old_path)
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
import skip_full_resident as full
import skip_component_layout as layout
import skip_single_press_v2 as receipt
import skip_frame_service as service
import map_postdecode_hook as post
from map_asset_preflight import SOURCE,PREFIX

sha=lambda b:hashlib.sha256(b).hexdigest()
BOOT=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes()
MAP=(ROOT/'private/research/battle/main_MAP.decompressed').read_bytes()
BASE=old.B
OLD_BUILD=json.loads((ROOT/'private/candidates/map-skip-v004/BUILD.json').read_text())
assert sha(BASE[0x200000:0x210000])==OLD_BUILD['layout']['code_sha256']
target=bytearray(BOOT);target[0x22f0]=8
CORE,CONTRACT,MF=full.contract(BOOT,bytes(target),MAP)
C,A=MF['components'],MF['addresses']
old.C=C;old.A=A # old scheduling model consults current wait label/state addresses
SOURCE_FILES={str(Path(x.__file__).resolve().relative_to(ROOT)):sha(Path(x.__file__).read_bytes())
 for x in list(sys.modules.values()) if getattr(x,'__file__',None)
 and Path(x.__file__).resolve().is_relative_to(ROOT/'tools') and Path(x.__file__).suffix=='.py'}
assert struct.unpack_from('<II',BASE,service.CALLSITE-0x80000000)==(service.PREIMAGE,service.DELAY)
oldplayer=OLD_BUILD['layout']['components']['mapped_adapter']['labels']['player']
assert struct.unpack_from('<II',BASE,post.PATCH-0x80000000)==(0x08000000|((oldplayer>>2)&0x3ffffff),0)
for p,pre,word in OLD_BUILD['loader_contract']['patches']:
 assert struct.unpack_from('<I',BASE,p-0x80000000)[0]==word,(hex(p),'captured v004 hook mismatch')
 assert struct.unpack_from('<I',BOOT,2048+p-0x80030000)[0]==pre
assert struct.unpack_from('<II',MAP,post.PATCH-0x80116370)==post.PAIR
assert sha(BASE[SOURCE-0x80000000:SOURCE-0x80000000+PREFIX])==sha((ROOT/'private/research/battle/main_ANIME.DAT').read_bytes()[:PREFIX])

class Model(old.Model):
 def __init__(self,cost):
  super().__init__(cost)
  # This is a freshly initialized candidate fixture, NOT a hot code upgrade.
  self.code.update(old.g['words'](CORE,layout.CODE))
  self.memory.b[layout.CODE-0x80000000:layout.CODE_END-0x80000000]=CORE
  for p,pre,word in CONTRACT['patches']:
   assert struct.unpack_from('<I',BOOT,2048+p-0x80030000)[0]==pre
   self.code[p]=word;self.put(p,word)
  player=C['mapped_adapter']['labels']['player']
  for p,word in ((post.PATCH,0x08000000|((player>>2)&0x3ffffff)),(post.PATCH+4,0)):
   self.code[p]=word;self.put(p,word)
  self.stage='candidate native cold initializer: discard all captured owned metadata/data'
  assert self.invoke(MF['init_entry'],budget=1000000)==1
  assert self.get(MF['ready_address'])==0
  for name in ('controller','gpu','lease','asset','task','master','seal','transaction','actors','snapshot','refresh','plan'):
   row=next(x for x in MF['spans'] if x['name']=='state:'+name)
   assert not any(self.memory.b[row['start']-0x80000000:row['end']-0x80000000]),name
  # Only receipt bytes contain a previously issued input/VM ownership fact.
  # No old master seal/controller/transaction phase/function pointer is imported.
  lo=receipt.STATE-0x80000000;hi=receipt.STATE_END-0x80000000
  self.memory.b[lo:hi]=BASE[lo:hi]
  assert self.get(receipt.STATE+receipt.VALID)==1 and self.get(receipt.STATE+receipt.STAGE)==3
  assert struct.unpack_from('<I',BASE,OLD_BUILD['layout']['ready_address']-0x80000000)[0]==1
  self.put(MF['ready_address'],1) # explicit verified MAP installation boundary, not decoder/cache simulation
  self.stage='fresh ownership fixture ready; native admission has not executed'
  self.setup=self.row()
  self.setup['all_candidate_lifecycle_metadata_zero_before_receipt_import']=True
  self.setup['cold_initializer_instructions']=self.ticks
  self.setup['receipt_import_sha256']=sha(BASE[lo:hi])
  self.setup['cold_initialized_ownership_range']=[hex(layout.CODE_END),hex(layout.END)]
 def step(self):
  w=self.code[self.pc]
  if w>>26==0 and w&63 in (17,19):
   pc=self.pc;v=self.r[(w>>21)&31];fn=w&63
   self.code[pc]=0
   try:super().step()
   finally:self.code[pc]=w
   if fn==17:self.hi=v
   else:self.lo=v
   return
  super().step()

def run(cost):
 m=Model(cost);rows=[{'fresh_fixture':m.setup}];before_enqueues=0
 reached=False
 try:
  for frame in range(3):
   m.stage=f'frame {frame}: actual patched31B84 wrapper/nativeDrawSync(0)/active service'
   calls=m.executed.count(service.DRAW_SYNC)
   m.invoke(service.CALLSITE,end=service.RETURN,budget=8000000)
   assert m.executed.count(service.DRAW_SYNC)-calls==1
   rows.append({'after_native_prefence_wrapper':m.row()})
   m.stage=f'frame {frame}: original31EFC..31F64 CLUT/ClearOTag/DrawOTag'
   m.invoke(0x80031efc,end=0x80031f64)
   before_enqueues+=1
   rows.append({'after_native_enqueues':m.row()})
   m.stage=f'frame {frame}: actual nativeVM93/newgate admission or wait'
   m.invoke(0x800b6e90,budget=5000000)
   rows.append({'after_native_VM':m.row()})
   assert m.get(0x800fdc48)==0x80074046
   assert m.get(A['controller'])==1 and m.get(A['gpu'])==0
   # Newly admitted controller waits. VM is not allowed to acquire after enqueue.
   assert m.executed.count(C['presentation_master']['labels']['acquire'])==0
   assert m.get(A['master']+12)==1
   m.stage=f'frame {frame}: native frame increment/parity31C18..31C40'
   m.invoke(0x80031c18,end=0x80031c40)
   rows.append({'after_native_frame_suffix':m.row()})
 except old.BackupReached:
  reached=True
  assert m.stage.endswith('active service'),m.stage
  assert m.deadline is None and m.get(0x800613a4)==m.get(0x800613a8)
  assert m.get(A['controller'])==1 and m.get(A['transaction'])==1 and m.get(A['gpu'])==1
  assert m.get(0x1f801074)==0 # original GPU helper masks only its critical section
  rows.append({'original_StoreImage_entry_before_primitive':m.row()})
 assert reached,'did not reach first backup primitive in finite scheduling window'
 assert before_enqueues==1
 assert m.executed.count(service.DRAW_SYNC)==3 # frame0 wrapper, frame1 wrapper, helperDrawSync(1)
 assert m.executed.count(C['frame_service']['labels']['entry'])==2
 assert m.executed.count(C['presentation_master']['labels']['acquire'])==1
 assert not m.waits,m.waits
 protected_unchanged=all(bytes(m.memory.b[lo:hi])==BASE[lo:hi] for lo,hi in ((0xfdd00,0xfdda0),(0x1e6000,0x1ebb20)))
 assert protected_unchanged
 assert not m.load_hazards,m.load_hazards
 return {'service_ticks_per_DMA_word':cost,'outcome':'actual candidate native wrapper reached original StoreImage entry before the next native CLUT/OT enqueue; stopped before backup primitive',
  'rows':rows,'DMA_events':m.events,'native_DMA_irq_calls':m.irq_calls,
  'wrapper_entries':m.executed.count(C['frame_service']['labels']['entry']),
  'native_DrawSync_entries':m.executed.count(service.DRAW_SYNC),'master_acquire_entries':m.executed.count(C['presentation_master']['labels']['acquire']),
  'gpu_queue_waits':m.waits,'load_hazards':m.load_hazards,
  'original_result160_and_all_unit_records_unchanged':protected_unchanged}

def noowner(cost):
 outputs={}
 for wrapped in (False,True):
  class NativeReturnModel(Model):
   def step(self):
    if self.pc==C['frame_service']['base']+20:
     self.native_post=(list(self.r),self.hi,self.lo)
    super().step()
  m=NativeReturnModel(cost)
  assert m.get(A['controller'])==0
  m.stage='noowner original native CLUT/OT enqueue fixture'
  m.invoke(0x80031efc,end=0x80031f64)
  if not wrapped:
   m.code[service.CALLSITE]=service.PREIMAGE;m.put(service.CALLSITE,service.PREIMAGE)
  before=bytes(m.memory.b[layout.CODE_END-0x80000000:layout.END-0x80000000])
  m.r=[0x12300000+i*0x10011 for i in range(32)];m.r[0]=0;m.r[28]=0x80072528
  m.hi=0x13579bdf;m.lo=0x2468ace0
  initial=m.row();count=m.executed.count(service.DRAW_SYNC)
  m.stage='noowner '+('candidate wrapper' if wrapped else 'original31B84 native call')
  m.invoke(service.CALLSITE,end=service.RETURN,budget=8000000)
  assert m.executed.count(service.DRAW_SYNC)-count==1
  assert m.r[2]==0 and m.r[29]==0x801ff000 and m.r[31]==service.RETURN
  assert bytes(m.memory.b[layout.CODE_END-0x80000000:layout.END-0x80000000])==before
  assert m.deadline is None and m.get(0x800613a4)==m.get(0x800613a8)
  assert not m.load_hazards,m.load_hazards
  if wrapped:
   post,hi,lo=m.native_post
   assert all(m.r[i]==post[i] for i in range(32) if i not in(29,31))
   assert (m.hi,m.lo)==(hi,lo)
  outputs['wrapper' if wrapped else 'original']={'registers':m.r[:],'HI':m.hi,'LO':m.lo,
   'before':initial,'after':m.row(),'owned_state_data_unchanged':True,'native_DrawSync_calls':1,
   'exact_post_native_registers_HILO_restored':True if wrapped else None}
 baseline=outputs['original'];candidate=outputs['wrapper']
 diff=[{'register':i,'original':hex(baseline['registers'][i]),'wrapper':hex(candidate['registers'][i])}
       for i in range(32) if baseline['registers'][i]!=candidate['registers'][i]]
 # Native callee-saved ABI and result must match. Caller-scratch differences,
 # if any, remain explicit (native returnRA/SP-derived values or clock-query
 # residues can differ because wrapper genuinely adds a call frame/time).
 assert all(baseline['registers'][i]==candidate['registers'][i] for i in (0,2,*range(16,24),28,29,30,31))
 assert (baseline['HI'],baseline['LO'])==(candidate['HI'],candidate['LO'])
 return {'service_ticks_per_DMA_word':cost,'cases':outputs,'all_registers_equal':not diff,
  'register_differences':diff,'native_ABI_result_saved_registers_HILO_SP_RA_equal':True,
  'no_candidate_owned_state_or_data_mutation':True}

def main():
 cases=[run(1),run(400)]
 noowner_cases=[noowner(1),noowner(400)]
 unchanged={p:sha((ROOT/p).read_bytes())==h for p,h in SOURCE_FILES.items()}
 assert all(unchanged.values()),'source changed during audit; rerun against a coherent source snapshot'
 report={'status':'BOUNDED_FRESH_CANDIDATE_NATIVE_SCHEDULING_REGRESSION_NOT_RUNTIME',
  'candidate_core_sha256':sha(CORE),'captured_RAM_sha256':sha(BASE),
  'captured_v004_core_sha256':OLD_BUILD['layout']['code_sha256'],
  'original_BOOT_sha256':sha(BOOT),'original_MAP_sha256':sha(MAP),
  'candidate_source_sha256':SOURCE_FILES,'source_unchanged_during_run':True,
  'candidate_frame_service':C['frame_service'],'candidate_controller':C['presentation_controller'],
  'candidate_hook_patches':CONTRACT['patches'],'cases':cases,'noowner_native_transparency':noowner_cases,
  'fixture_provenance':['Captured state2 native game RAM/code and resolved result are retained, except exact independently verified BOOT/MAP hook replacements and candidate code owner.',
   'Candidate resident cold initializer executes and clears every owned byte80210000..80230FFF before any admission. No old controller/master/transaction/lease/asset metadata survives.',
   'The only imported owned data is exact captured256B sealed receipt and ready=1 installation boundary; newly linked VM gate recreates master/seal/plan/assets/controller state via actual admission.',
   'MAP decode/cache and actual input/setup/prelude are outside this scheduling regression; their receipt/ready boundary is explicit, not silently claimed native execution.'],
  'model_assumptions':['One tick per executed instruction, not physical PS1 cycles.',
   'DMA duration is native BCR or actual capturedOT linked-word count times scenario cost1 or400; completion only when finite service budget elapses.',
   'Native registeredDMA2 callback80053FB0 executes at explicit host IRQ-context boundary honoringI_MASK/DICR, not BIOS/CP0 timing.',
   'GPU command/read-ready bits fixed; no independent raster/FIFO/VRAM-data model. No forced frame completion, queue edits, guard bypass or result changes.',
   'VSync timeout/callback queries use ticks-derived values. Native VBlank pacing, render callbacks/GTE and fresh packet generation omitted; original main counter/parity suffix executes.',
   'MTHI/MTLO use standardMIPS-I semantics in local model for the new transparent wrapper.'],
  'restore_contract_scope':['This regression stops before firstStoreImage and does not prove completed acquisition, retirement/restore progress or whole-game success.',
   'Source design routesRUN/fence/RESTORE through the same pre-enqueue successfulDrawSync window, but those phases require separate transaction/lifecycle coverage.',
   'RetirementF->F+1 submit/drain barrier and palette restore/upload/drain multi-frame chain remain mandatory; an idle issued queue alone cannot establish unsentOT safety.']}
 out=ROOT/'private/research/battle/PREFENCE_NATIVE_SCHEDULING_AUDIT.json'
 out.write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'report':str(out),'sha256':sha(out.read_bytes()),'core':sha(CORE),'noowner_native_transparency':noowner_cases,'cases':[{k:v for k,v in row.items() if k not in('DMA_events',)}for row in cases]},indent=2))
if __name__=='__main__':main()
