"""Explicit mixed-state resolved lethal fixture. No actual-input replay or stubs."""
from pathlib import Path
import hashlib,json,struct,sys
R=Path(__file__).resolve().parents[3];P=R/'private/user_states/v005-lethal-20261027T0332';sys.path.insert(0,str(R/'tools'))
from native_mips import Machine,words
class Mem:
 def __init__(self,b):self.b=bytearray(b)
 def __getitem__(self,p):
  if not 0x80000000<=p<0x80800000:raise KeyError(hex(p))
  return self.b[p-0x80000000]
 def __setitem__(self,p,v):
  if not 0x80000000<=p<0x80800000:raise KeyError(hex(p))
  self.b[p-0x80000000]=v
class CPU(Machine):
 def step(self):
  w=self.code[self.pc]
  if w>>26==0 and w&63 in (25,27):
   x,y=self.r[(w>>21)&31],self.r[(w>>16)&31];fn=w&63;pc=self.pc
   if fn==25:value=x*y;lo=value&0xffffffff;hi=value>>32
   else:
    if not y:raise ValueError('unmodelled divide by zero')
    lo=x//y;hi=x%y
   self.code[pc]=0
   try:super().step()
   finally:self.code[pc]=w
   self.lo,self.hi=lo,hi;return
  if w>>26==0 and w&63==7:
   pc=self.pc;self.code[pc]=(w&0x001ff800)|((self.r[(w>>21)&31]&31)<<6)|3
   try:return super().step()
   finally:self.code[pc]=w
  return super().step()
a=(P/'state1.ram').read_bytes();b=(P/'state2.ram').read_bytes()
boot=(R/'private/inputs/main/identity/BOOT.bin').read_bytes();mp=(R/'private/research/battle/main_MAP.decompressed').read_bytes()
code=words(boot[2048:],0x80030000);code.update(words(mp,0x80116370))
ids=list(b[0x212000+24:0x212000+28:4])+list(b[0x212000+28:0x212000+32:4]);assert ids==[7,1]
for role,u in enumerate(ids):assert a[0x1e6000+324*u:0x1e6000+324*(u+1)]==b[0x212400+324*role:0x212400+324*(role+1)]
results=[]
for flag in (0,1):
 m=CPU(dict(code),0x800b6e90);m.memory=Mem(a);m.r[28]=0x80072528;m.r[29]=0x801ff000;m.r[31]=0x81234560
 for i,v in enumerate(b[0xfdd00:0xfdda0]):m.put(0x800fdd00+i,v,1)
 for i,u in enumerate(ids):m.put(0x80116188+i,u,1)
 m.put(0x800fdc48,0x8011779d);m.put(0x800fdc4c,0x3d);m.put(0x800fdcfc,0)
 m.put(0x800fdcf4,1);m.put(0x800fdca8,0x80116e3a)
 m.put(0x800fed60,(m.get(0x800fed60,1)&~0x40)|(flag<<6),1)
 first=len(m.writes);entries=0;error=None;boundaries=[];commit_end=None
 for n in range(50000):
  if m.pc==0x80141fb4:entries+=1
  if m.pc==0x800b6e98:
   pair=(m.get(0x800fdc4c),m.get(0x800fdc48));boundaries.append([hex(x)for x in pair])
   if pair==(0x8b,0x8011779f):commit_end=len(m.writes)
   if pair in[(0x20,0x80117c67),(0x0e,0x801177a8)]:break
  if m.pc in (0xa0,0xb0,0xc0,0x81234560):error='unmodeled BIOS or frame-return frontier';break
  try:m.step()
  except Exception as e:error=f'{type(e).__name__}: {e}';break
 else:error='instruction budget'
 result={'flag1_fixture':flag,'stop_pc':hex(m.pc),'instructions':len(m.executed),'error':error,'original3D00_entries':entries,'boundaries':boundaries,'hp':[(m.get(0x801e6000+324*u)>>13)&0x1ffff for u in ids],'writes':[{'address':hex(p),'width':n,'value':hex(v)}for p,n,v in m.writes[first:]],'load_hazards':m.load_hazards}
 assert commit_end is not None and entries==1 and not error and not m.load_hazards
 commit_writes=m.writes[first:commit_end]
 logical=[{'address':hex(p),'width':n,'value':hex(v)}for p,n,v in commit_writes if not 0x801fe000<=p<0x80200000 and p not in(0x800fdc48,0x800fdc4c,0x800fdcfc)]
 result['original_commit_logical_writes']=logical
 result['unit_outcomes']=[{'id':u,'sha256':hashlib.sha256(bytes(m.get(0x801e6000+324*u+i,1)for i in range(324))).hexdigest(),'HP':(m.get(0x801e6000+324*u)>>13)&0x1ffff,'EN':m.get(0x801e6000+324*u+9,1)}for u in ids]
 result['result_records_unchanged']=bytes(m.get(0x800fdd00+i,1)for i in range(160))==b[0xfdd00:0xfdda0]
 assert result['result_records_unchanged']
 spans=[(0x80101c98,120),(0x801160f0,16),(0x80116328,4),(0x800851ac,128),(0x80065504,0x4000),(0x80210000,0x21000)]
 result['resource_and_owned_spans_unchanged']={hex(p):bytes(m.get(p+i,1)for i in range(n))==a[p&0x7fffff:(p&0x7fffff)+n] for p,n in spans}
 assert all(result['resource_and_owned_spans_unchanged'].values())
 results.append(result);print(flag,len(m.executed),hex(m.pc),error,result['hp'],entries)
assert results[0]['original_commit_logical_writes']==results[1]['original_commit_logical_writes']
assert results[0]['unit_outcomes']==results[1]['unit_outcomes']
report={'native_commit_logical_writes_and_full_units_equal_between_arms':True,'status':'explicit mixedstate fixture, original native code no functionstubs','identity':'state1 unit7 andunit1 all324B each exactlyequal state2 admitted precommit actor seals; state1 currentparticipants7/255 differ because targetnotyetselected, so participant7/1 explicitlyinstalled fromstate2snapshot.', 'changes':'Copy state2 resolved160B records and participantIDs7/1 onto state1 RAM; syntheticVM3D00 entry,depth1 stack16E3A,SP/RA; flag1armsfixtureonly. No resource/guardvalueforcing.', 'rows':results,'limits':['Not actual input progression or complete CPU/scheduler/BIOS/GPU emulation','State2 resolvedrecord issamefight captured aftercommit; beforeactoridentity proven byfull324B seals','Only standardunsigneddivision/multiplication/SRAV model extensions; no gamehelperstubs','No production or media modifications']}
(P/'LETHAL_COMMIT_FIXTURE.json').write_text(json.dumps(report,indent=2)+'\n')
