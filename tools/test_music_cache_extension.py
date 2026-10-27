# SPDX-License-Identifier: MIT
import unittest,json,struct,copy
from pathlib import Path
import music_cache_extension as e
import resident_loader as l
import music_raw_pool as pool
from native_mips import Machine,words
from verify_lzb_native import Trace
class ExtensionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  root=Path(__file__).resolve().parents[1];b=root/'private/inputs/main/identity/BOOT.bin';ram=root/'private/user_states/NEWBOOTEXE_1.ram'
  if not b.exists()or not ram.exists():raise unittest.SkipTest('private originals absent')
  cls.boot=b.read_bytes();t=bytearray(cls.boot);t[0x22f0]=8
  data=ram.read_bytes();dirs={f:struct.unpack_from('<6I',data,0x780ac+24*f)for f in (12,13)}
  rows=json.loads((root/'docs/NEW_MUSIC_PARTIAL_READER_AUDIT.json').read_text())['rows'];cat=[(q['file'],q['offset'],q['length'])for q in rows]
  cls.image,cls.c,cls.m=e.contract(cls.boot,bytes(t),(root/'private/research/battle/main_MAP.decompressed').read_bytes(),cat,dirs,1)
 def test_exact_old_core_hooks_and_new_geometry(self):
  self.assertEqual(l.sha(self.image[:65536]),e.scatter.LEGACY_SHA)
  self.assertEqual(self.m['extension_used_bytes'],8880)
  self.assertEqual(self.m['extension_stored_bytes'],10240)
  self.assertEqual(self.image[65536+8880:],bytes(10240-8880))
  self.assertTrue(all(x['size']%2048==0 for x in self.c['chunks']))
  self.assertEqual(len(self.c['patches']),15)
  self.assertEqual(e.validate_loader(self.c),self.c['scatter_manifest']['code_extents'])
  g=l.generate(self.c);self.assertTrue(g['exe'].startswith(b'PS-X EXE'))
  for patch in (self.c['patches']):self.assertEqual(struct.unpack_from('<I',self.boot,2048+patch[0]-0x80030000)[0],patch[1])
  d=copy.deepcopy(self.c);d['patches'][0]=(d['patches'][0][0],d['patches'][0][1],0)
  with self.assertRaises(ValueError):l.generate(d)
 def test_real_cold_init_once_no_payload_or_gap_writes(self):
  code=words(self.image[:65536],0x80200000);code.update(words(self.image[65536:],e.BASE));m=Machine(code,self.m['init_entry'])
  for x in self.c['scatter_manifest']['code_extents']:
   b=self.image[x['file_offset']:x['file_offset']+x['size']];m.memory.update({x['destination']+i:v for i,v in enumerate(b)})
  m.r[29]=0x801ff000;m.r[31]=0x81234560;m.executed=Trace();m.put(0x80300000,0x12345678);m.put(0x807ffffc,0x87654321);m.put(0x80248000,0x1234)
  m.writes=[];calls=0
  while m.pc!=0x81234560:
   if m.pc==self.m['legacy_layout']['init_entry']:calls+=1
   self.assertLess(m.executed.count,1000000);m.step()
  self.assertEqual(calls,1);self.assertEqual(m.r[2],1);self.assertFalse(m.load_hazards)
  self.assertEqual(m.get(e.META),pool.MAGIC);self.assertEqual(m.get(e.BUSY),0);self.assertEqual(m.get(e.PLAN),0)
  for i in range(pool.SLOTS):
   self.assertEqual(m.get(e.META+32+i*48),0);self.assertEqual(m.get(e.META+32+i*48+20),0)
  self.assertEqual(m.get(0x80300000),0x12345678);self.assertEqual(m.get(0x807ffffc),0x87654321);self.assertEqual(m.get(0x80248000),0x1234)
  for p,n,_ in m.writes:self.assertTrue(0x80210000<=p<p+n<=0x8023d000 or e.META<=p<p+n<=e.END or 0x801fe000<=p<p+n<=0x801ff000,hex(p))
if __name__=='__main__':unittest.main()
