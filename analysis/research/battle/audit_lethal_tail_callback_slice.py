"""Finite native outcome continuation with only selected-unit callback slice.
No recipient/IP assignment, fake queue completion, GPU/BIOS or resource stubs.
"""
from pathlib import Path
import json,hashlib
R=Path.cwd();P=R/'private/user_states/v005-lethal-20261027T0332'
src=R/'analysis/research/battle/audit_lethal_commit_fixture.py';g={'__file__':str(src),'__name__':'archived_fixture'}
exec(compile(src.read_text(),str(src),'exec'),g)
m=g['m'];start=len(m.executed);trace=[];calls=[];frames=[];count3d01=0;returns3d01=0;ret3d01=None;reason=None;phase='VM'
for steps in range(200000):
 if m.pc==0x81234560:
  if len(frames)>=30:reason='native frame budget';break
  before=m.get(0x80116190,2);ctx=(m.pc,m.next_pc,m.r[:],m.pending_load,m.lo,m.hi)
  m.pc=0x8012638c;m.next_pc=m.pc+4;m.r[31]=0x81234564;cbstart=len(m.executed)
  try:
   for _ in range(4000):
    if m.pc==0x81234564:break
    if m.pc in(0xa0,0xb0,0xc0):raise ValueError('BIOS in callback slice')
    m.step()
   else:raise ValueError('callback instruction budget')
  except Exception as e:reason=f'callback frontier {hex(m.pc)} {type(e).__name__}:{e}';break
  after=m.get(0x80116190,2);frames.append({'instructions':len(m.executed)-cbstart,'recipient_before':before,'recipient_after':after,'pending_opcode':hex(m.get(0x800fdc4c)),'pending_ip':hex(m.get(0x800fdc48))})
  m.pc,m.next_pc,m.r,m.pending_load,m.lo,m.hi=ctx
  # Re-enter ordinary VM function at its frame entry, never assign VM globals.
  m.pc=0x800b6e90;m.next_pc=m.pc+4;m.r[31]=0x81234560
 if m.pc==0x800b6e98:
  row=[hex(m.get(0x800fdc4c)),hex(m.get(0x800fdc48)),m.get(0x80116190,2)]
  if not trace or trace[-1]!=row:trace.append(row)
 if m.pc==0x80142944:count3d01+=1;ret3d01=m.r[31]
 if ret3d01 is not None and m.pc==ret3d01:
  returns3d01+=1;reason='original3D01 completed';break
 if m.pc in(0x80141fb4,0x80032a18,0x80032a8c,0x80032b00,0x80032c08,0x8014f030):calls.append({'entry':hex(m.pc),'args':[hex(v)for v in m.r[4:8]]})
 if m.pc in(0xa0,0xb0,0xc0):reason='BIOS boundary before executing '+hex(m.pc);break
 try:m.step()
 except Exception as e:reason=f'{type(e).__name__}:{e}';break
else:reason='finite instruction budget'
r={'status':'Bounded original tail with real selected-unit callback slice afterVMreturn','stop':reason,'pc':hex(m.pc),'instructions':len(m.executed)-start,'dispatch':trace,'frame_callback_slices':frames,'calls':calls,'original3D01_entries':count3d01,'original3D01_returns':returns3d01,'original3D00_reentries_after_fixture':sum(x['entry']=='0x80141fb4'for x in calls),'reader_busy_gate_800785EC':hex(m.get(0x800785ec)),'copy_source_a2':hex(m.r[6]),'queue_count':m.get(0x8015bcdc),'queue_first_type':m.get(0x8015ba9e,1),'load_hazards':m.load_hazards,'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'archived_fixture_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'limits':['Mixedstate resolvedlethal fixture already documented; fixture flag1set testsnative no-rebuild route, not production globalflagchange.','Normalframe modeledonlyby native12638C selectedunit callback. No fullcallback0/render/task/GPU/IRQ/audio/BIOS execution.','VMglobals/recipient/queue/effectready never assigned duringtail; helperreturn CPUcontext restored as explicit standalone callback boundary.','No gamefunction stubs or forcedresource completion; stopat firstunsupportedboundary.']}
assert r['original3D00_reentries_after_fixture']==0
(P/'LETHAL_TAIL_CALLBACK_SLICE.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))

r['resource_frontier']={'site':'8011AC78 2B0703 ->8014D770 ->8014F084 ->80032A18(file25,dest801B0000).','native_gate':'80032A18 readsword800785EC; nonzero branches32A74 returning0 without32C08 readsetup. 14F09C adoptsv0as64KiBcopysource; modelstops14F110 reading0.', 'captured_gates':{str(i):hex(int.from_bytes((P/f'state{i}.ram').read_bytes()[0x785ec:0x785f0],'little'))for i in(1,2)},'limit':'No emulated reader completion orclearing busybit. Address0 isunmappedinstrictmodel; notassertedhardwareexception. Sourcepreflight notfaked.'}
r['source_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
(P/'LETHAL_TAIL_CALLBACK_SLICE.json').write_text(json.dumps(r,indent=2)+'\n')
