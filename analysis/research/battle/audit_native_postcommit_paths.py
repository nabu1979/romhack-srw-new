"""Read-only nativeVM/3D00/flag1 arms on existing synthetic nonlethal fixtures.
No production hook and no claim full real input or lethal event execution.
"""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[3];P=ROOT/'private/user_states/v005-lethal-20261027T0332';sys.path.insert(0,str(ROOT/'tools'))
from test_post3f_commit_route import route,DISPATCH,FRAME,RETURN,IP,OPCODE,DEPTH,STACK,UNITS,ROLE_IDS,RECORD
from native_mips import Machine
rows=[];original_step=Machine.step
for name,decision in [('player_165B3',0),*[("player_171CD",i) for i in range(5)],('counter',0)]:
 for flag1 in (False,True):
  transitions=[]
  def capture(m):
   if m.pc==DISPATCH:
    state=[m.get(DEPTH),[hex(m.get(STACK+4*i))for i in range(m.get(DEPTH))]]
    if True:
     transitions.append({'opcode':hex(m.get(OPCODE)),'ip':hex(m.get(IP)),'stack':state})
   return original_step(m)
  Machine.step=capture
  try:m,old=route(name,decision)
  finally:Machine.step=original_step
  before_flags=m.get(RECORD);before_global=m.get(0x800fed60,1)
  # Explicit test fixture only: exercise the two stock flag arms, never realRAM.
  m.put(0x800fed60,(before_global&~0x40)|(0x40 if flag1 else 0),1)
  begin=len(m.executed);commits=0
  for count in range(5000):
   if m.pc==DISPATCH:
    transitions.append({'opcode':hex(m.get(OPCODE)),'ip':hex(m.get(IP)),'stack':[m.get(DEPTH),[hex(m.get(STACK+4*i))for i in range(m.get(DEPTH))]]})
   if m.pc==0x80141fb4:commits+=1
   if m.pc==DISPATCH and (m.get(OPCODE),m.get(IP)) in ((0x0e,0x801177a8),(0x20,0x80117c67)):break
   if m.pc==RETURN:raise AssertionError('unexpected native frame return')
   m.step()
  else:raise AssertionError('bounded route')
  expected=(0x0e,0x801177a8) if flag1 else (0x20,0x80117c67)
  assert (m.get(OPCODE),m.get(IP))==expected
  hp=[(m.get(UNITS+u*0x144)>>13)&0x1ffff for u in ROLE_IDS]
  assert hp==[1000,970] and commits==1 and m.get(RECORD)==before_flags
  assert bool(m.get(0x800fed60,1)&0x40)==flag1 and not m.load_hazards
  rows.append({'route':name,'decision':decision,'fixture_flag1':flag1,'dispatch_path':transitions,
   'stop_opcode':hex(m.get(OPCODE)),'stop_ip':hex(m.get(IP)),
   'stop_stack':[hex(m.get(STACK+i*4))for i in range(m.get(DEPTH))],
   'original3D00_entries':commits,'hp_after':hp,'record_flags_unchanged':True,'global_flag1_preserved_by_native_path':True,
   'instructions_after_commit_boundary':len(m.executed)-begin,'named_reader_entries_seen':[hex(x) for x in m.executed if x in (0x80032a8c,0x80032b00,0x80032c08)],'native_calls':[hex(x) for x in sorted(set(m.executed)) if x in (0x80141fb4,0x80032a8c,0x80032b00,0x80032c08)]})
report={'status':'14 native synthetic cases PASS, all dispatch points, no production hook', 'rows':rows,
 'source_test_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
 'owner_contract_candidate':{
 'mint':'Only after successful display controller result1 and fully restored GPU/CPU lease, accepted93 owner GEN/SEQ plus fullreturnstack authenticated; never cleanfallback/cancel/FAULT.',
 'expected_stack_transform':{'player165B3':'P+[165B3,17340] -> P+[16E3A]','player171CD':'P+[165A2,171CD,17340] -> P+[16E3A]','counter':'P+[16F99] -> P+[16FA2]'},
 'matching':'Exact MAP identity/overlay1, native opcode92 operandIP177A2, expected transformed fullprefix/depth, same VM root/generation and successfulone-shot token. Reject mismatched prefix/depth, priorcommitunobserved, restore/rootinit, newprompt/newseq, unknownroute.',
 'original_commit':'3D00 must execute originally once beforejoin. Tokenmust notcall3D00 itself, modifyresults/flags, orskip scenario/death/rewardqueue. Recordobservedcommit completion separately ifstrict assurance required.',
 'consume':'At authenticated177A2 only, one-shot success receipt may choose original177A7join withoutwritingglobalflag1. Repeated/expired/cancel/fallback shouldexecute original92.',
 'conservative_frontier':'Counter optionalchild has BIOS/CD frontier inexistingtest; model doesnotcloseit. Prefixtransform inferredfrom nochildsyntheticpath mustnotlicense skip ofchild.'},
 'callee_effects_and_gap':['20/00..03 MAPrenderstate/geometry/resources/VRAM rebuild','30/00,30/02,26,24/01,31/01,22/01,27/01,27/11 and2DFF owner/visibility/updateeffects incompletelyaudited','0E0000 UIreset','13/00/0C paletteinterpolationcontrol (captured0 notblack)','2B00 resetsall96tasks/arena/textureowners','2B0700 reloadsMAP/ANIME resources','20/04/80 then81 callbackregistration'],
 'native_flag1_contract':'Original flag1set skipsbothbattle-scene suffix andwhole17C66 rebuild. This provesanexistingpairedpath, notallpartialskipvariants satisfyitsresourceinvariants. Successfullease/restoration plusrouteowner conditions requireintegrationproof.',
 'limits':['Fixturesstartafter93 atstock08, notrealfinalinputcapture; resultrecord/unit/UI decisions synthesized as documented in test_post3f_commit_route.py.', 'Only helper-free nonlethal3D00 tested here; actuallethalstate establishespostcommitchild capture butnotmodelkill/rewards equivalence.', 'Stopbefore original177A7close or17C66child firstopcode. Later scenario3D01/reward/defeatqueue preserved by proposedjoin location, notexecuted inthese6cases.', 'No policy wrapper/MIPSproduction implementation, no media or source edits.']}
(P/'NATIVE_POSTCOMMIT_PATHS.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS',len(rows))

# One additional native counter-child ingress: intentionally NOT licensed onward.
child_path=[]
def capture_child(m):
 if m.pc==DISPATCH:child_path.append({'opcode':hex(m.get(OPCODE)),'ip':hex(m.get(IP)),'stack':[m.get(DEPTH),[hex(m.get(STACK+4*i))for i in range(m.get(DEPTH))]]})
 return original_step(m)
Machine.step=capture_child
try:cm,cr=route('counter',child=True)
finally:Machine.step=original_step
child_path.append({'opcode':hex(cm.get(OPCODE)),'ip':hex(cm.get(IP)),'stack':[cm.get(DEPTH),[hex(cm.get(STACK+4*i))for i in range(cm.get(DEPTH))]]})
assert (cm.get(OPCODE),cm.get(IP))==(0x0f,0x8007420a)
report['counter_child_reject_frontier']={'path':child_path,'stop':'0F operand8007420A before native voice/read child; invalidate proposed postcommit-skip token rather than manufacture child completion','original3D00_executed':False,'note':'Existing counter_child_frontier() independently proves subsequent original file0C native read request before BIOSA0, not completedI/O.'}
report['unique_dispatch_sites']=sorted(set((r['opcode'],r['ip']) for row in rows for r in row['dispatch_path']))
report['allowlist_scope']='Observed14synthetic nochild paths only. Use exact opcode,operandIP and route-relativefullstack shapes, not addressranges; anyunlisted dispatch or counterchild invalidates. These tests do not prove every original handler transitively free of resource effects; namedreader absence is a narrower fact.'
assert all(not row['named_reader_entries_seen']for row in rows)
report['total_cases']=15
report['source_test_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
(P/'NATIVE_POSTCOMMIT_PATHS.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS 14 commit cases + 1 counterchild frontier; unique dispatch sites',len(report['unique_dispatch_sites']))
