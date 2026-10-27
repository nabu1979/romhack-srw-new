# SPDX-License-Identifier: MIT
"""Private exact-target differential tests; no runtime visual claim."""
import copy,json,struct,unittest
from pathlib import Path
import window_frame_target as w
import resident_loader as l
import early_input_extension as e
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'private/candidates/integrated-v011-restored'
@unittest.skipUnless((BASE/'target_profile.json').is_file(),'verified private v011 required')
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.base=(BASE/'SLPS_005.50').read_bytes();cls.mp=json.loads((BASE/'target_profile.json').read_text());cls.target,cls.p=w.build(cls.base,cls.mp)
 def test_only_four_words_and_stp_preserved(self):
  changed=[i for i,(a,b) in enumerate(zip(self.base,self.target)) if a!=b]
  self.assertTrue(changed);self.assertTrue(all(w.OFFSET<=i<w.OFFSET+8 for i in changed))
  self.assertEqual(self.base[:w.OFFSET],self.target[:w.OFFSET]);self.assertEqual(self.base[w.OFFSET+8:],self.target[w.OFFSET+8:])
  self.assertTrue(all(a&0x8000==b&0x8000 for a,b in zip(w.OLD,w.NEW)))
  # Whole CLUT except indices6..9, including inner-line colors0..5, stays exact.
  start=w.OFFSET-12
  self.assertEqual(self.base[start:w.OFFSET],self.target[start:w.OFFSET]);self.assertEqual(self.base[w.OFFSET+8:start+512],self.target[w.OFFSET+8:start+512])
 def test_reject_arbitrary_or_stale_palette_and_data(self):
  for at in [w.OFFSET-2,w.OFFSET,w.OFFSET+8,0x22f0,0x800863ec-0x80030000+2048]:
   bad=bytearray(self.target);bad[at]^=1;p=copy.deepcopy(self.p);p['target_sha256']=l.sha(bad)
   with self.assertRaises((ValueError,AssertionError)):w.validate(bytes(bad),p)
  for key,value in [('address',w.ADDRESS+2),('new_words',list(w.NEW[:-1])+[0x8000]),('schema','unknown')]:
   p=copy.deepcopy(self.p);p[key]=value
   with self.assertRaises((ValueError,AssertionError)):w.validate(self.target,p)
 def test_existing_source_contract_and_core_exact(self):
  original=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes();mp=(ROOT/'private/research/battle/main_MAP.decompressed').read_bytes();profile=json.loads((BASE/'music_profile.json').read_text())
  args=(original,self.target,mp,profile['catalog'],{int(k):v for k,v in profile['directory_words'].items()},profile['revision'],self.p)
  core,c,m=e.contract(*args);oldc=json.loads((BASE/'contract.json').read_text())
  self.assertEqual(core,(BASE/'NEWCORE.BIN').read_bytes());self.assertEqual(c['patches'],[tuple(p)for p in oldc['patches']]);self.assertEqual(len(c['patches']),19)
  for k in ['chunks','scatter_manifest','init_entry','data_ranges','metadata_ranges','early_confirmation_profile']:
   self.assertEqual(json.loads(json.dumps(c[k])),oldc[k],k)
  self.assertNotEqual(c['body_crc'],oldc['body_crc']);self.assertEqual(c['header_crc'],oldc['header_crc'])
  new=l.generate(c);old=l.generate(oldc);self.assertEqual(old['exe'],(BASE/'NEWBOOT.EXE').read_bytes());self.assertEqual(len(new['exe']),len(old['exe']))
  # Generated wrapper instruction geometry is unchanged; only expected body CRC immediates differ.
  diffs=[(a,b)for a,b in zip(old['rows'],new['rows']) if a['word']!=b['word']]
  self.assertEqual(len(diffs),2)
  self.assertTrue(all(a['pc']==b['pc'] and a['word']>>16==b['word']>>16 for a,b in diffs))
if __name__=='__main__':unittest.main()
