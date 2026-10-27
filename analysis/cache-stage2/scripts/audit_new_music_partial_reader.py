"""Native NEW music table + partial reader metadata only; no CD transfer/audio."""
import sys,json,hashlib,struct
from pathlib import Path
sys.path.insert(0,'tools')
from native_mips import Machine,words
from verify_lzb_native import Trace
ROOT=Path.cwd();boot=Path('private/inputs/main/identity/BOOT.bin').read_bytes();mp=Path('private/research/battle/main_MAP.decompressed').read_bytes();ram=Path('private/user_states/NEWBOOTEXE_1.ram').read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(boot)=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50';assert sha(mp)=='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
m=Machine(words(boot[2048:],0x80030000),0);m.memory={0x80000000+i:v for i,v in enumerate(ram[:0x200000])};m.memory.update({0x80030000+i:v for i,v in enumerate(boot[2048:])})
m.memory.update({0x800780ac+i:v for i,v in enumerate(ram[0x780ac:0x785ec])})
STOP=0x81234560;SP=0x801ff000;DST=0x801b0000;REQ=0x801fd000;OUT=0x801fd100

def run(pc,args,stop_at=(),complete_pump=False):
 m.r=[0]*32;m.r[4:4+len(args)]=args;m.r[28]=0x80072528;m.r[29]=SP;m.r[31]=STOP;m.pc=pc;m.next_pc=pc+4;m.pending_load=None;m.executed=Trace();m.load_hazards=[]
 while m.pc!=STOP and m.pc not in stop_at:
  assert m.executed.count<20000,(hex(m.pc),m.executed.count)
  if complete_pump and m.pc==0x80032da0:
   m.r[2]=5;m.pc=m.r[31];m.next_pc=m.pc+4;continue
  try:m.step()
  except Exception as e:raise RuntimeError((hex(m.pc),hex(m.code[m.pc]),str(e))) from e
 assert not m.load_hazards
 return m.r[2]

def bcd(b):return (b>>4)*10+(b&15)
def lba(p):return bcd(m.get(p,1))*4500+bcd(m.get(p+1,1))*75+bcd(m.get(p+2,1))-150
entries=json.loads(Path('private/inputs/main/identity/IDENTITY.json').read_text())['entries']
for f,name in [(12,'BGM_SEQ.BIN'),(13,'BGM_VAB.BIN')]:
 d=0x800780ac+24*f;assert lba(d)==entries[name]['lba'] and m.get(d+4)==entries[name]['size']
for i in range(47):assert m.get(0x800862c8+4*i,2)==i and m.get(0x800862ca+4*i,2)==i
rows=[]
for kind,entry,file in [('SEQ',0x80034a90,12),('VAB',0x80034b08,13)]:
 for index in range(47):
  run(entry,[0xff00+index,OUT]);f,o,n=[m.get(OUT+i*4)for i in range(3)];assert f==file
  d=0x800780ac+24*f;base=lba(d);size=m.get(d+4);off=o%2048;count=(off+n+2047)//2048
  m.put(0x800fe2d0,0x20);m.put(SP+16,REQ)
  run(0x80032c08,[f,DST,o,n]);ret=m.r[2]
  assert lba(REQ)==base+o//2048 and m.get(REQ+12)==count and ret==DST+off and m.get(REQ+16)==ret and m.get(REQ+8)==DST and m.get(REQ+24)==1
  assert o+n<=size and DST+count*2048<=0x80200000
  instructions=m.executed.count
  m.put(0x800785ec,0);run(0x80032a8c,[f,DST,o,n],complete_pump=True);assert m.r[2]==DST+off and m.r[29]==SP and m.r[16:21]==[0]*5
  rows.append({'kind':kind,'id':hex(0xff00+index),'file':f,'offset':o,'length':n,'offset_mod_2048':off,'directory_lba':base,'directory_bytes':size,'read_lba':lba(REQ),'read_sectors':count,'read_bytes':count*2048,'return_pointer':hex(ret),'source_logical_bounds':True,'low_2MiB_destination_bounds':True,'native_setup_instructions':instructions,'native_wrapper_return_with_explicit_completion_stub':hex(m.r[2])})
# Negative boundaries are observations of original native behavior, not new guards.
negative=[]
m.put(0x800785ec,1);run(0x80032a8c,[12,DST,482451,24110],stop_at=(0x80032c08,0x80032da0));assert m.pc==STOP and m.r[2]==0
negative.append({'case':'busy_sync_wrapper','return':0,'setup_or_pump_entered':False})
m.put(0x800fe2d0,0);m.put(SP+16,REQ);run(0x80032c08,[12,DST,482451,24110],stop_at=(0x80056af4,));assert m.pc==0x80056af4
negative.append({'case':'CD_mode20h_absent_unknown_backend','native_boundary':'80056AF4 path construction; file-open follows, not executed','CD_geometry_not_admitted':True})
m.put(0x800fe2d0,0x20);m.put(SP+16,REQ);size=entries['BGM_SEQ.BIN']['size'];run(0x80032c08,[12,DST,size+1,1])
negative.append({'case':'logical_file_bounds_violation','offset':size+1,'length':1,'directory_size':size,'native_setup_still_returns_pointer':hex(m.r[2]),'requires_new_cache_guard':True})
m.put(SP+16,REQ);run(0x80032c08,[12,DST,482451,0]);assert m.get(REQ+12)==((482451%2048+size-482451+2047)//2048)
negative.append({'case':'zero_length_means_remaining_file_not_empty','effective_length':size-482451,'sectors':m.get(REQ+12),'not_present_in_94_music_requests':True})
r={'script_sha256':sha(Path(__file__).read_bytes()),'status':'PASS_NATIVE_PARTIAL_READER_METADATA','boot_sha256':sha(boot),'map_sha256':sha(mp),'state_ram_sha256':sha(ram),'rows':rows,'negative_cases':negative,'summary':{'table_pairs':47,'requests':94,'unaligned_requests':sum(x['offset_mod_2048']!=0 for x in rows),'max_request_bytes':max(x['length']for x in rows),'max_sector_span_bytes':max(x['read_bytes']for x in rows),'native_sdk_lba_conversions_executed':['8004BFAC','8004BEA8'],'directory_matches_original_ISO':True,'table_from_exact_original_BOOT':True,'unknown_backend_rejected_for_cache_design':True},'limits':['No actual CD transfer, decode, SPU/audio or timing verification.','State RAM provides directory fixture only; matches original ISO metadata. Music tables and code from exact original BOOT.','Native sync wrapper completion5 explicitly stubbed at32DA0; no read success proven.','Native setup does not reject out-of-file bounds; cache must validate independently.','No load-delay hazards in all modeled executions.']}
Path('private/research/battle/NEW_MUSIC_PARTIAL_READER_AUDIT.json').write_text(json.dumps(r,indent=2)+'\n');print('PASS',len(rows),max(x['read_bytes'] for x in rows))
