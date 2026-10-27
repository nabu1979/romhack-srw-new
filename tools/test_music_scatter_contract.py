# SPDX-License-Identifier: MIT
import unittest,copy
import music_scatter_contract as s
import resident_scatter_contract as old
from skip_full_resident import generate
class MusicScatterTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.core,_=generate();cls.ext=bytes((i*7)&255 for i in range(4096));cls.image=cls.core+cls.ext;cls.m=s.build(cls.core,cls.ext,metadata_bytes=0x1000)
 def test_geometry_identity(self):
  self.assertTrue(s.validate(self.m,self.image));self.assertEqual([x['size']for x in self.m['chunks']],[32768,32768,4096]);self.assertEqual(self.m['payload'],[0x80300000,0x80800000])
  self.assertEqual(self.m['zero_ranges'],[[0x80210000,0x8023d000],[0x80250000,0x80251000]])
  with self.assertRaises(ValueError):old.validate(self.m,self.image)
  v1=old.build(self.core,self.ext,metadata_bytes=256,payload_bytes=36864)
  with self.assertRaises(ValueError):s.validate(v1,self.image)
 def test_no_payload_zero_no_gap_or_original_mutation(self):
  memory={s.PAYLOAD[0]:0x12,s.PAYLOAD[1]-1:0x34,0x80248000:0x56,0x80100000:0x78};before=dict(memory)
  out=s.copy_and_initialize_model(self.m,self.image,memory);self.assertEqual(memory,before)
  for p,v in before.items():self.assertEqual(out[p],v)
  self.assertNotIn(s.PAYLOAD[0]+1,out)
  for lo,hi in self.m['zero_ranges']:self.assertTrue(all(out[p]==0 for p in range(lo,hi)))
  self.assertEqual(bytes(out[s.BASE+i]for i in range(s.CORE_SIZE)),self.core)
  self.assertEqual(bytes(out[s.EXT_BASE+i]for i in range(len(self.ext))),self.ext)
  owned=[(s.BASE,s.BASE+s.CORE_SIZE),(s.EXT_BASE,s.EXT_BASE+len(self.ext))]+self.m['zero_ranges']
  self.assertTrue(all(p in before or any(lo<=p<hi for lo,hi in owned)for p in out))
 def test_failclosed_mutations(self):
  mutations=[lambda m:m.update(schema='new-resident-scatter-proposal-v1'),lambda m:m.update(production_supported=True),lambda m:m['code_extents'][0].update(sha256='0'*64),lambda m:m['code_extents'][1].update(destination=s.OLD_ZERO[0]),lambda m:m['metadata'].__setitem__(0,s.EXT_BASE),lambda m:m['metadata'].__setitem__(1,s.METADATA_BASE+s.METADATA_MAX+4),lambda m:m['payload'].__setitem__(0,0x80260000),lambda m:m['payload'].__setitem__(1,s.RAM_END+4),lambda m:m['zero_ranges'].append(m['payload']),lambda m:m.update(no_zero_ranges=[]),lambda m:m.update(payload_initialization='zeroed'),lambda m:m['chunks'][2].update(destination=s.BASE),lambda m:m['chunks'][0].update(crc32=0),lambda m:m.update(file_crc32=0),lambda m:m.update(publication_rule='early')]
  for mutate in mutations:
   with self.subTest(mutate=mutate):
    m=copy.deepcopy(self.m);mutate(m)
    with self.assertRaises(ValueError):s.validate(m,self.image)
  for image in (self.image[:-4],self.image+b'1234',b'X'+self.image[1:]):
   with self.assertRaises(ValueError):s.validate(self.m,image)
 def test_constructor_bounds_and_exact_legacy(self):
  for core,ext,md in [(bytes(65536),self.ext,4),(self.core,b'',4),(self.core,b'123',4),(self.core,bytes(8864),4),(self.core,bytes(0x4004),4),(self.core,self.ext,0),(self.core,self.ext,3),(self.core,self.ext,s.METADATA_MAX+4)]:
   with self.assertRaises(ValueError):s.build(core,ext,metadata_bytes=md)
  m=s.build(self.core,bytes(0x4000),metadata_bytes=s.METADATA_MAX);self.assertTrue(s.validate(m,self.core+bytes(0x4000)))
 def fixture_contract(self):
  # Synthetic trusted baseline tests set identity, not original BOOT preimages.
  legacy=[(0x80040000+i*4,0x11110000+i,0x22220000+i)for i in range(13)]
  rd=s.EXT_BASE;ini=rd+4
  c=dict(scatter_manifest=copy.deepcopy(self.m),aux_base=s.BASE,reserved_end=s.BASE+s.CORE_SIZE,aux_size=len(self.image),aux_sha256=self.m['file_sha256'],aux_crc=self.m['file_crc32'],chunks=[dict(offset=x['file_offset'],destination=x['destination'],size=x['size'],crc=x['crc32'])for x in self.m['chunks']],metadata_ranges=[(0x80210000,0x80220000)],data_ranges=[(0x80220000,s.OLD_ZERO[1]),tuple(self.m['metadata']),s.PAYLOAD],patches=legacy+[(p,s.ORIGINAL_READ_JAL,0x0c000000|((rd>>2)&0x3ffffff))for p in s.MUSIC_SITES],init_entry=ini)
  return c,legacy,rd
 def test_exact_hook_and_loader_binding(self):
  c,legacy,rd=self.fixture_contract();self.assertEqual(len(s.bind_loader_contract(c,legacy,rd)),2)
  for mutate in [lambda c:c['patches'].pop(),lambda c:c['patches'].__setitem__(0,(0x80040000,0x11110000,0)),lambda c:c['patches'].append((0x80034280,0,0)),lambda c:c.update(init_entry=s.PAYLOAD[0]),lambda c:c.update(aux_crc=0),lambda c:c['chunks'][2].update(destination=s.BASE),lambda c:c['data_ranges'].append((0x80260000,0x80270000))]:
   d=copy.deepcopy(c);mutate(d)
   with self.assertRaises(ValueError):s.bind_loader_contract(d,legacy,rd)
 def test_private_exact_original_legacy_hook_baseline(self):
  from pathlib import Path
  import skip_full_resident as legacy
  root=Path(__file__).resolve().parents[1];bp=root/'private/inputs/main/identity/BOOT.bin';mp=root/'private/research/battle/main_MAP.decompressed'
  if not bp.exists()or not mp.exists():self.skipTest('private original unavailable')
  original=bp.read_bytes();target=bytearray(original);target[0x22f0]=8
  core,contract,_=legacy.contract(original,bytes(target),mp.read_bytes())
  self.assertEqual(core,self.core);c,_,reader=self.fixture_contract();old=contract['patches']
  self.assertEqual(len(old),13)
  c['patches']=list(old)+[(p,s.ORIGINAL_READ_JAL,0x0c000000|((reader>>2)&0x3ffffff))for p in s.MUSIC_SITES]
  self.assertEqual(len(s.bind_loader_contract(c,old,reader)),2)
  for p in s.MUSIC_SITES:
   self.assertEqual(int.from_bytes(original[2048+p-0x80030000:2048+p-0x80030000+4],'little'),s.ORIGINAL_READ_JAL)
if __name__=='__main__':unittest.main()
