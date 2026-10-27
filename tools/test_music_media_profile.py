# SPDX-License-Identifier: MIT
import unittest,struct
from pathlib import Path
import music_media_profile as p
import bgm_replacement as b
import bgm_target_contract as target
import music_cache_extension as ext
class ProfileTests(unittest.TestCase):
 def test_BCD_matches_known_original_records(self):
  self.assertEqual(p.location(1046),bytes.fromhex('00157100'))
  self.assertEqual(p.location(1421),bytes.fromhex('00207100'))
  with self.assertRaises(ValueError):p.location(276420)
 def test_final_compact_files_tables_and_extension(self):
  root=Path(__file__).resolve().parents[1];base=root/'private/inputs/srw3-v11'
  paths=[root/'private/inputs/main/identity/BOOT.bin',base/'new-original-bgm/BGM_SEQ.BIN',base/'new-original-bgm/BGM_VAB.BIN',base/'F_BGM.BIN']
  if not all(x.exists()for x in paths):self.skipTest('private originals absent')
  original,seq,bank,source=[x.read_bytes()for x in paths]
  out,r=b.build(original,seq,bank,source,compact_equal_seq=True)
  profile=p.build(out['boot'],out['seq'],out['bank'],{'BGM_SEQ.BIN':(1046,len(out['seq'])),'BGM_VAB.BIN':(1404,len(out['bank']))})
  self.assertEqual(len(profile['catalog']),94);self.assertEqual(len(set(profile['catalog'])),93)
  mem8=bytearray(original);mem8[0x22f0]=8;mem8=bytes(mem8)
  final=b.apply_table_patches(mem8,r['table_patches']);tp=target.build(mem8,final,r['table_patches'])
  image,c,m=ext.contract(original,final,(root/'private/research/battle/main_MAP.decompressed').read_bytes(),profile['catalog'],profile['directory_words'],profile['revision'],tp)
  self.assertEqual(c['target_sha256'],b.sha(final));self.assertEqual(len(c['patches']),15)
  import resident_loader
  resident_loader.generate(c)
if __name__=='__main__':unittest.main()
