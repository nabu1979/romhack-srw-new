# SPDX-License-Identifier: MIT
"""Explicit native-reader model; run from repo root, private inputs required."""
from pathlib import Path
import sys,struct,json,hashlib
sys.path.insert(0,str(Path.cwd()/'tools'))
from native_mips import Machine,words
from verify_lzb_native import Trace
boot=Path('private/inputs/main/identity/BOOT.bin').read_bytes();mp=Path('private/research/battle/main_MAP.decompressed').read_bytes();ram=Path('private/user_states/NEWBOOTEXE_1.ram').read_bytes()
assert hashlib.sha256(boot).hexdigest()=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
info=json.loads(Path('private/inputs/main/identity/IDENTITY.json').read_text())['entries']['MAP/BOM0_0.DAT'];transfer=bytearray()
with Path('private/inputs/main/disc/original (Track 1).bin').open('rb') as f:
 for lba in range(info['lba'],info['lba']+18):f.seek(lba*2352+24);transfer+=f.read(2048)
# Keep SDK position converters native; only hardware command/read/sync boundaries modeled.
reports=[]
for pending in (0,2):
 code=words(boot[2048:],0x80030000);code.update(words(mp,0x80116370));m=Machine(code,0x8014f084,[0]*32)
 m.memory={0x80000000+i:b for i,b in enumerate(ram)};m.executed=Trace();m.r[4]=0x25;m.r[29]=0x801fe000;m.r[31]=0x81234560
 tail=bytes((i*37+11)&255 for i in range(28672));m.memory.update({0x801b9000+i:b for i,b in enumerate(tail)})
 calls=[];sync=0
 while m.pc!=0x81234560:
  if m.executed.count>100000:raise RuntimeError('budget')
  if m.pc in (0x8004ba74,0x8004ba04,0x8004e4f4,0x8004e5fc):
   pc=m.pc;args=m.r[4:7].copy();calls.append({'entry':hex(pc),'args':[hex(v)for v in args]})
   if pc==0x8004ba74:assert args[0]==2;m.r[2]=1
   elif pc==0x8004ba04:m.r[2]=2
   elif pc==0x8004e4f4:
    assert args==[18,0x801b0000,0x80],args
    m.memory.update({args[1]+i:b for i,b in enumerate(transfer)});m.r[2]=1
   else:sync+=1;m.r[2]=1 if sync<=pending else 0
   m.pc=m.r[31];m.next_pc=m.pc+4
  else:m.step()
 expected=bytes(transfer)+tail
 out=bytes(m.get(0x80178000+i,1)for i in range(65536))
 assert out==expected and not m.load_hazards
 assert m.get(0x800fe2d0)&0x200==0
 reports.append({'pending_readsync_polls':pending,'native_instruction_count':m.executed.count,'calls':calls,'copy64KiB_equal_read18sectors_plus_preserved_tail':True,'load_hazards':len(m.load_hazards),'native_sdk_position_converters_executed':all(m.executed.addresses[x]>0 for x in (0x8004bfac,0x8004bea8))})
r={'status':'PASS_EXPLICIT_CD_BOUNDARY_MODEL','cases':reports,'limits':['Actual command/read/readsync are modeled; no physical CD or IRQ timing','Native original F084, syncwrapper, requestsetup/pump and SDK LBA converters executed','Original64KiBcopy verified including 28KiB preexisting staging tail; no cache implementation yet']}
Path('docs/BOM_NATIVE_READ_BOUNDARY_CHECKS.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
