# SPDX-License-Identifier: MIT
"""Native BOM caller/read/setup/pump + generated cache/guard/CRC; CD/MMIO modeled.
Original game data remains private. This does not replay GPU, IRQ or physical CD.
"""
import unittest,hashlib
from pathlib import Path
from native_mips import Machine,words
from verify_lzb_native import Trace
import bom_raw_cache as c
import bom_cd_idle_guard as g
import map_asset_preflight as asset
from test_bom_raw_cache import fixture
ROOT=Path(__file__).resolve().parents[1]
BASE,GB,GS,CS,DATA=0x80400000,0x80410000,0x80420000,0x80420100,0x80430000
STOP=c.PARENT
class NativeBoundaryTests(unittest.TestCase):
 def machine(self,cached):
  boot=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes();mp=(ROOT/'private/research/battle/main_MAP.decompressed').read_bytes()
  ram=(ROOT/'private/user_states/NEWBOOTEXE_1.ram').read_bytes()
  self.assertEqual(hashlib.sha256(boot).hexdigest(),'72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50')
  self.assertEqual(hashlib.sha256(mp).hexdigest(),'32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab')
  code=words(boot[2048:],0x80030000);code.update(words(mp,0x80116370));m=Machine(code,0x8014f084)
  m.memory={0x80000000+i:b for i,b in enumerate(ram[:0x200000])};m.memory.update({0x80116370+i:b for i,b in enumerate(mp)})
  p,pa=asset.generate();gb,ga=g.generate(GB,GS);cb,ca=c.generate(BASE,pa.labels['crc'],ga.labels['acquire'],ga.labels['release'],state=CS,payload=DATA)
  for addr,b in ((asset.ENTRY,p),(GB,gb),(BASE,cb)):
   m.code.update(words(b,addr));m.memory.update({addr+i:v for i,v in enumerate(b)})
  if cached:m.code[0x8014f090]=0x0c000000|((ca.labels['entry']>>2)&0x3ffffff)
  for lo,n in ((GS,g.SIZE),(CS,c.STATE_SIZE)):
   for p in range(lo,lo+n,4):m.put(p,0)
  # Explicit resident lifecycle boundary; no claim native input->MAP bootstrap replay.
  m.put(c.FIELDS[1],7);m.put(c.FIELDS[2],1)
  for p,v in ((0x1f801074,0x1d),(0x1f801070,0),(0x1f8010b8,0),(0x1f8010f4,0)):m.put(p,v)
  m.put(0x1f801800,0x58,1)
  return m,ca,ga
 def run_call(self,m,raw,pending=2):
  tail=bytes((i*37+11)&255 for i in range(28672));m.memory.update({c.DEST+c.SIZE+i:b for i,b in enumerate(tail)})
  r=[0x11220000+i for i in range(32)];r[0]=0;r[4]=0x25;r[29]=0x801fe000;r[31]=STOP
  m.r=r.copy();m.pc=0x8014f084;m.next_pc=m.pc+4;m.pending_load=None;m.executed=Trace();m.writes=[];m.load_hazards=[]
  calls=[];sync=0;critical=0;maxcritical=0
  while m.pc!=STOP:
   self.assertLess(m.executed.count,3000000)
   if m.get(0x1f801074,2)==0:critical+=1;maxcritical=max(maxcritical,critical)
   else:critical=0
   if m.pc in (0x8004ba74,0x8004ba04,0x8004e4f4,0x8004e5fc):
    self.assertEqual(m.get(0x1f801074,2),0x1d,'No CD polling inside critical')
    pc=m.pc;args=m.r[4:7].copy();calls.append((pc,args))
    if pc==0x8004ba74:self.assertEqual(args[0],2);m.r[2]=1
    elif pc==0x8004ba04:m.r[2]=2
    elif pc==0x8004e4f4:
     self.assertEqual(args,[18,c.DEST,0x80]);m.memory.update({c.DEST+i:b for i,b in enumerate(raw)});m.r[2]=1
    else:sync+=1;m.r[2]=1 if sync<=pending else 0
    m.pc=m.r[31];m.next_pc=m.pc+4
   else:m.step()
  self.assertFalse(m.load_hazards);self.assertEqual(m.r[16:32],r[16:32])
  self.assertEqual(m.get(0x1f801074,2),0x1d);self.assertEqual(m.get(GS),0)
  self.assertEqual(bytes(m.get(0x80178000+i,1)for i in range(65536)),raw+tail)
  self.assertEqual(bytes(m.get(c.DEST+c.SIZE+i,1)for i in range(len(tail))),tail)
  self.assertFalse(m.get(0x800fe2d0)&0x200)
  return {'instructions':m.executed.count,'read_calls':sum(p==0x8004e4f4 for p,_ in calls),'readsync_calls':sync,'max_critical_instructions':maxcritical,'native_input_callee_regs_preserved':True,'copy_and_stale_tail_equal':True,'load_hazards':len(m.load_hazards)}
 def test_native_baseline_cold_warm_and_media_change(self):
  raw=fixture();m,_,_=self.machine(False);baseline=self.run_call(m,raw);del m
  m,_,_=self.machine(True);cold=self.run_call(m,raw);self.assertEqual(m.get(CS),1)
  warm=self.run_call(m,raw);self.assertEqual(warm['read_calls'],0);self.assertEqual(warm['readsync_calls'],0)
  m.put(c.FIELDS[3],1);changed=self.run_call(m,raw);self.assertEqual(changed['read_calls'],1)
  self.assertEqual(baseline['read_calls'],1);self.assertEqual(cold['read_calls'],1)
  self.assertLess(warm['max_critical_instructions'],26000)
  print('BOM native modeled boundary',dict(baseline=baseline,cold=cold,warm=warm,media_change=changed))
if __name__=='__main__':unittest.main()
