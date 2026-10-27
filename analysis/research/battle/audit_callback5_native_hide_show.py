"""Private original callback5/0E01 CPU-only hide/show lifecycle evidence.

Uses captured v004 native RAM, not a v005 runtime capture. Native SDK packet
constructors/ClearOTag execute; no GPU/DMA/whole-frame or visible-pixel claim.
"""
from pathlib import Path
import hashlib,json,struct,sys
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'tools'),str(Path(__file__).resolve().parent)]
from check_state1_callback_subset import machine,run,read,ranges
RAM=ROOT/'private/user_states/v004-20261027T0149/state2.ram'
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'
B=RAM.read_bytes();BOOT_B=BOOT.read_bytes();MAP_B=MAP.read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(B)=='d1ee8a20febc7d4ad5d1f238cb8b15900ec88c1944f2e25a271f6a74401b926d'
assert sha(BOOT_B)=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
assert sha(MAP_B)=='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
STOP=0x81234560;HEAD=0x800f83e4;STRIDE=0x11e4;CALLBACK=0x800dab20
HIDE_OPERAND=0x801172c6;SHOW_OPERAND=0x801172f4
for p,expected in ((HIDE_OPERAND,b'\x01\x00\x00'),(SHOW_OPERAND,b'\x01\x01\x00')):
 assert B[p-0x80000000:p-0x80000000+3]==expected
 assert MAP_B[p-0x80116370:p-0x80116370+3]==expected

PROTECTED={'other_callback5_records':(HEAD+STRIDE,3*STRIDE),'callback_table':(0x80115eac,64),
 'callback8_owner':(0x8006f504,0xb10),'old_task_pool':(0x80069504,0x6000),
 'palettes':(0x80061504,0x8000),'texture_owner0':(0x800851ac,12),
 'resolved_results':(0x800fdd00,160),'all_unit_records':(0x801e6000,0x5b20),
 'candidate_metadata_data':(0x80210000,0x21000)}

def audit(flip):
 m=machine(B,CALLBACK);m.r[28]=0x80072528;m.put(0x800fe334,flip)
 assert m.get(HEAD)==0x008b0005 and all(not m.get(HEAD+i*STRIDE)&1 for i in range(1,4))
 assert m.get(0x80115ec0)==CALLBACK
 protected={k:read(m,p,n)for k,(p,n)in PROTECTED.items()}
 otbase=0x800fe338+flip*1024;ot=otbase+11*4
 insertions=[];executed=set();original_step=m.step
 def step():
  if m.pc==0x80051408:insertions.append((m.r[4],m.r[5]))
  executed.add(m.pc);original_step()
 m.step=step
 def invoke(entry,args=()):
  m.r[31]=STOP
  for i,v in enumerate(args):m.r[4+i]=v
  m.writes=[];m.executed=[]
  return run(m,entry,STOP)
 def clear_native():
  # Exact original main31F40 target/arguments; CPU ClearOTag, not a forced GPU drain.
  row=invoke(0x800522dc,(otbase,256))
  assert all(0x801fef00<=p<p+n<=0x801ff000 or otbase<=p<p+n<=otbase+1024 for p,n,v in m.writes)
  return row['instructions']
 def render(name):
  insertions.clear();before=bytes(m.memory.b);headbefore=m.get(ot)
  row=invoke(CALLBACK)
  external=[(p,n,v)for p,n,v in m.writes if not 0x801fef00<=p<p+n<=0x801ff000]
  for p,n,v in external:
   assert HEAD+0x100c<=p<p+n<=HEAD+0x11dc or ot<=p<p+n<=ot+4
  chain=[p for o,p in reversed(insertions)];assert all(o==ot for o,p in insertions)
  # Walk only the newly prepended prefix, never assert stale submitted packets vanished.
  cur=m.get(ot)&0xffffff
  for packet in chain:
   assert cur==(packet&0xffffff)
   cur=m.get(packet)&0xffffff
  assert cur==(headbefore&0xffffff)
  spr=[p for p in chain if m.get(p+4)>>24==0x65]
  active=bool(m.get(HEAD)&1)
  assert len(chain)==(5 if active else 0) and len(spr)==(2 if active else 0)
  assert m.executed.count(0x800dab8c)==int(active)
  assert all(read(m,p,n)==protected[k]for k,(p,n)in PROTECTED.items())
  return {'phase':name,'instructions':row['instructions'],'active_head':hex(m.get(HEAD)),
   'new_packet_prefix':[hex(p)for p in chain],'new_sprite_packets':[hex(p)for p in spr],
   'active_body_visits':m.executed.count(0x800dab8c),
   'outside_stack_write_ranges':ranges(p+i for p,n,v in external for i in range(n)),
   'OT_head_before':hex(headbefore),'OT_head_after':hex(m.get(ot)),
   'other_records_callbacks_pool_palettes_results_units_candidate_state_unchanged':True}
 def action(name,operand):
  # Explicit harness VM operand cursor; actual pristine MAP bytes, not a new script.
  m.put(0x800fdc48,operand);before=bytes(m.memory.b);head=m.get(HEAD);otbefore=m.get(ot)
  row=invoke(0x800bf0ac)
  assert m.r[2]==0x6003 and m.get(0x800fdc48)==operand
  expected=head&~1 if name=='hide' else head|1
  assert m.writes==[(HEAD,4,expected)],m.writes
  assert m.get(ot)==otbefore # hide is NOT retrospective OT unlinking
  assert all(read(m,p,n)==protected[k]for k,(p,n)in PROTECTED.items())
  changes=[i for i,(x,y)in enumerate(zip(before,m.memory.b))if x!=y]
  assert changes==[HEAD-0x80000000]
  return {'action':name,'operand_IP':hex(operand),'instructions':row['instructions'],
   'return':'6003','only_write':[hex(HEAD),4,hex(expected)],
   'VM_operand_IP_preserved':True,'existing_OT_head_preserved':True,
   'all_other_native_and_candidate_memory_unchanged':True}
 rows=[]
 rows.append({'native_ClearOTag_instructions':clear_native()})
 rows.append(render('active original callback5'))
 rows.append(action('hide',HIDE_OPERAND))
 rows.append(render('hidden immediately: no new packets; old OT prefix deliberately remains'))
 rows.append({'native_ClearOTag_instructions':clear_native()})
 rows.append(render('hidden on native fresh OT bank: no record0 references added'))
 rows.append(action('show',SHOW_OPERAND))
 rows.append({'native_ClearOTag_instructions':clear_native()})
 rows.append(render('native next-prompt show: record0 packets return'))
 for pc in executed:
  assert m.code[pc]==struct.unpack_from('<I',BOOT_B,0x800+pc-0x80030000)[0],hex(pc)
 assert not m.load_hazards,m.load_hazards
 return {'flip':flip,'actual_capture_flip':struct.unpack_from('<I',B,0xfe334)[0],
  'OT_slot':hex(ot),'rows':rows,'all_executed_code_matches_original_BOOT':True,
  'native_SDK_functions_not_stubbed':['800522DC ClearOTag','80052D78','80051408 AddPrim','800515D4','800514E4'],
  'load_hazards':[]}

def main():
 report={'status':'PASS_BOUNDED_ORIGINAL_CALLBACK5_HIDE_SHOW_CPU_MODEL_NOT_V005_RUNTIME',
  'input_RAM_sha256':sha(B),'input_resident_core_sha256':sha(B[0x200000:0x210000]),
  'original_BOOT_sha256':sha(BOOT_B),'original_MAP_sha256':sha(MAP_B),
  'audit_source_sha256':sha(Path(__file__).read_bytes()),'cases':[audit(0),audit(1)],
  'fixture_boundaries':['Copied immutable v004 state2 RAM; no v005 capture is claimed.',
   'Synthetic CPU entry/SP/return and VM operand cursors172C6/172F4 are explicit; actual pristine native MAP hide/show operand bytes are used.',
   'flip0 orflip1 is explicit case input. Original native ClearOTag for the selected bank executes before each fresh-bank packet test.',
   'Original callback5 and all its SDK packet constructors execute without stubs. No GPU/MMIO/IRQ/whole native frame or visible pixels are modeled.'],
  'conclusions':['Native record0 hide changes only bit0 and stops subsequent callback5 record0 packet/OT construction; other records and all callback registrations survive.',
   'Native next-prompt show reenables the same record and restores both sprite packets plus three draw-env packets.',
   'Hide does not remove an already linked/submitted packet. The production retire frame+next native enqueue/drain barrier remains necessary.'],
  'limits':['No source/media changes or raw RAM copies emitted; JSON contains hashes/counts/addresses/derived flags only.',
   'This proves source-native hide/render/show semantics, not direct identification of the users v005 visible prompt or GPU presentation success.']}
 out=ROOT/'private/research/battle/V005_CALLBACK5_NATIVE_HIDE_SHOW.json'
 out.write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'report':str(out),'SHA256':sha(out.read_bytes()),'cases':[{'flip':x['flip'],'render_states':[(r['phase'],r['instructions'],len(r['new_packet_prefix']),len(r['new_sprite_packets']))for r in x['rows']if 'phase'in r]}for x in report['cases']]},indent=2))
if __name__=='__main__':main()
