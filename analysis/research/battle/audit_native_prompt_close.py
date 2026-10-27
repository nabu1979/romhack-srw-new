import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,'tools')
from native_mips import Machine,words
b=Path('private/inputs/main/identity/BOOT.bin').read_bytes();mp=Path('private/research/battle/main_MAP.decompressed').read_bytes()
ENTRY=0x800BF0AC;STOP=0x81234560;IP=0x800FDC48;HEAD=0x800F83E4
assert hashlib.sha256(b).hexdigest()=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
rows=[]
for index in range(4):
 for initial in [0x008B0005,0x008B0004,0xFFFFFFFF,0]:
  m=Machine(words(b[2048:],0x80030000),ENTRY)
  # Exact original0E01/action0/index0 script bytes; other indices synthetic operands.
  for p,v in enumerate(mp[0x801177A8-0x80116370:0x801177AB-0x80116370]):m.put(0x801177A8+p,v,1)
  m.put(0x801177AA,index,1);m.put(IP,0x801177A8)
  for i in range(4):m.put(HEAD+i*0x11E4,initial if i==index else 0xABCD0001)
  runs=[]
  for repeat in range(2):
   m.pc=ENTRY;m.next_pc=ENTRY+4;m.r[31]=STOP;m.writes=[]
   for count in range(100):
    if m.pc==STOP:break
    m.step()
   else:raise AssertionError('budget')
   expected=initial&~1
   assert m.get(HEAD+index*0x11E4)==expected and m.get(IP)==0x801177A8
   assert m.r[2]==0x6003 and m.writes==[(HEAD+index*0x11E4,4,expected)]
   assert all(m.get(HEAD+i*0x11E4)==0xABCD0001 for i in range(4)if i!=index)
   assert not m.load_hazards
   runs.append({'instructions':count,'head':hex(expected),'return':'6003','only_selected_head_written':True})
  rows.append({'record_index':index,'initial':hex(initial),'twice':runs})
r={'status':'bounded original nativeclose model; no UI raster/GPU/production change','native_handler':'800BF0AC','original_postcombat_close':'801177A7 0E01 action0 record0; operandIP801177A8','original_tail':'3D00 at1779C;8B0100/92+5 at1779E..177A3 either skips call177A4 or returnsfromit,then177A7close','semantic':'selected head&~1 only; does not clear data, palette, otherrecords, callbackregistration or VMIP','idempotent':'same head on secondcall; exactsame singleSW, not resourcefree/deallocation','script_warning':'handler reads globalVMIP+1/+2; cannot call from93 withitsIPunchanged','rows':rows,'limits':['record0usesactualpostcombatscript; otherindices syntheticoperands','fulloptionalpostcommit child80117C66 andrealGPU notexecuted','currentv005 exactwindowowner unavailable; useridentified movedplayeronly,counternoresidue']}
Path('private/research/battle/V005_NATIVE_PROMPT_CLOSE_MODEL.json').write_text(json.dumps(r,indent=2)+'\n');print('PASS',len(rows),'cases x2 native calls')
