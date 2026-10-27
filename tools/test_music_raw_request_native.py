# SPDX-License-Identifier: MIT
import unittest,struct,hashlib
from pathlib import Path
from native_mips import Machine,words
import music_raw_request_native as n
from music_raw_request import normalize,ISSUERS
BASE,STATE,SP,STOP=0x80400000,0x80410000,0x801ff000,0x81234560
CAT={(12,482451,24110),(13,2000,100)}
DIR={12:(0x123456,800000,1,2,3,4),13:(0x123456,2100,5,6,7,8)}
class NativeRequestTests(unittest.TestCase):
 def run_req(self,cat=CAT,dirs=DIR,revision=7,issuer=0x8003420C,file=12,dst=0x801b0000,offset=482451,length=24110,epoch=0,mutate=None):
  blob,a=n.generate(BASE,STATE,cat,dirs,revision);regs=[0x11220000+i for i in range(32)];regs[0]=0;regs[4:8]=[issuer,file,dst,offset];regs[29]=SP;regs[31]=STOP
  m=Machine(words(blob,BASE),a.labels['entry'],regs);m.memory.update({BASE+i:v for i,v in enumerate(blob)});m.put(SP+16,length);m.put(n.MEDIA_EPOCH,epoch)
  for f,ws in dirs.items():
   for i,w in enumerate(ws):m.put(n.DIRECTORY+24*f+4*i,w)
  for p in range(STATE,STATE+n.STATE_SIZE,4):m.put(p,0xaabbccdd)
  if mutate:mutate(m)
  m.hi=0xabc;m.lo=0xdef
  for _ in range(10000):
   if m.pc==STOP:break
   m.step()
  else:self.fail('budget')
  self.assertFalse(m.load_hazards);self.assertEqual(m.r[:2]+m.r[3:],regs[:2]+regs[3:]);self.assertEqual((m.hi,m.lo),(0xabc,0xdef))
  self.assertTrue(all(STATE<=p<STATE+n.STATE_SIZE or SP-n.FRAME<=p<SP for p,_,_ in m.writes))
  self.assertEqual(m.writes[10],(STATE,4,0))
  return m
 def test_unaligned_pure_match_and_publish_last(self):
  for file,off,size in CAT:
   issuer=next(k for k,v in ISSUERS.items()if v==file)
   for epoch in (0,17,0xfffffffe):
    for dst in (0x80190000,0x801b0000):
     m=self.run_req(file=file,issuer=issuer,offset=off,length=size,epoch=epoch,dst=dst)
     r=normalize(issuer,file,dst,off,size,file_size=DIR[file][1],media_epoch=epoch,revision=7,tuples=CAT)
     self.assertEqual(m.r[2],1);self.assertEqual([m.get(STATE+n.KEY+i*4)for i in range(5)],list(r.key))
     self.assertEqual([m.get(STATE+x)for x in (n.RAW_OFFSET,n.SPAN,n.DEST,n.RESULT,n.PREFIX,n.LENGTH)],[r.raw_offset,r.span,dst,r.result,off%2048,size])
     self.assertEqual([w for w in m.writes if STATE<=w[0]<STATE+n.STATE_SIZE][-1],(STATE,4,1))
 def test_runtime_fail_closed(self):
  for kw in ({'issuer':0x80034390},{'issuer':0x80034248},{'file':13},{'file':0xffffffff},{'offset':482452},{'length':24111},{'length':0},{'length':0xffffffff},{'dst':0x801b0001},{'dst':0x7ffffffc},{'dst':0x80200000},{'dst':0x801ffffc},{'epoch':0xffffffff}):
   with self.subTest(kw=kw):
    m=self.run_req(**kw);self.assertEqual(m.r[2],0);self.assertEqual(m.get(STATE),0)
  for i in range(6):
   m=self.run_req(mutate=lambda m,i=i:m.put(n.DIRECTORY+24*12+4*i,DIR[12][i]^1));self.assertEqual(m.r[2],0);self.assertEqual(m.get(STATE),0)
 def test_build_invalid_and_alias(self):
  for cat,dirs,rev in [(set(),DIR,7),({(12,799999,2)},DIR,7),({(12,0,0)},DIR,7),({(12,0,0x50001)},DIR,7),(CAT,DIR,0)]:
   with self.assertRaises(ValueError):n.generate(BASE,STATE,cat,dirs,rev)
  for base,state in [(BASE,BASE),(0x80100000,STATE),(BASE,0x80100000),(0x807ffffc,STATE),(BASE,0x807ffffc)]:
   with self.assertRaises(ValueError):n.generate(base,state,CAT,DIR,7)
 def test_max_span_and_destination_endpoint(self):
  cat={(12,0,0x50000)};dirs={**DIR,12:(0,0x50000,0,0,0,0)}
  m=self.run_req(cat=cat,dirs=dirs,offset=0,length=0x50000,dst=0x801b0000);self.assertEqual(m.r[2],1)
  m=self.run_req(cat=cat,dirs=dirs,offset=0,length=0x50000,dst=0x801b0004);self.assertEqual(m.r[2],0)
 def test_private_original_94_against_native_audit(self):
  root=Path(__file__).resolve().parents[1];bp=root/'private/inputs/main/identity/BOOT.bin';ap=root/'private/research/battle/NEW_MUSIC_PARTIAL_READER_AUDIT.json'
  if not bp.exists()or not ap.exists():self.skipTest('private original audit absent')
  import json
  b=bp.read_bytes();self.assertEqual(hashlib.sha256(b).hexdigest(),'72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50')
  audit=json.loads(ap.read_text());ram=(root/'private/user_states/NEWBOOTEXE_1.ram').read_bytes()
  dirs={f:struct.unpack_from('<6I',ram,0x780ac+24*f)for f in (12,13)}
  cat={(f,*struct.unpack_from('<II',b,2048+table-0x80030000+i*8))for f,table in [(12,0x800863ec),(13,0x80086568)]for i in range(47)}
  self.assertEqual(len(cat),94)
  for row in audit['rows']:
   f,o,l=row['file'],row['offset'],row['length'];m=self.run_req(cat=cat,dirs=dirs,file=f,issuer=next(k for k,v in ISSUERS.items()if v==f),offset=o,length=l)
   self.assertEqual(m.r[2],1);self.assertEqual(m.get(STATE+n.SPAN),row['read_bytes']);self.assertEqual(m.get(STATE+n.RESULT),int(row['return_pointer'],16))
   pure=normalize(next(k for k,v in ISSUERS.items()if v==f),f,0x801b0000,o,l,file_size=dirs[f][1],media_epoch=0,revision=7,tuples=cat)
   self.assertEqual([m.get(STATE+n.KEY+i*4)for i in range(5)],list(pure.key))
if __name__=='__main__':unittest.main()
