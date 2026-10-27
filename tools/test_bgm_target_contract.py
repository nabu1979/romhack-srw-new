# SPDX-License-Identifier: MIT
import unittest,copy
from pathlib import Path
import bgm_target_contract as t
import bgm_replacement as b
class TargetTests(unittest.TestCase):
 def test_only_authorized_tables_can_change(self):
  root=Path(__file__).resolve().parents[1];p=root/'private/inputs/main/identity/BOOT.bin'
  if not p.exists():self.skipTest('private original absent')
  old=bytearray(p.read_bytes());old[0x22f0]=8;old=bytes(old);patches=[]
  for a in t.TABLES:
   off=b.boot_offset(a);before=old[off:off+t.SIZE];after=bytearray(before);after[0]^=1
   patches.append(dict(address=a,old_hex=before.hex(),new_hex=after.hex()))
  target=b.apply_table_patches(old,patches);profile=t.build(old,target,patches);self.assertTrue(t.validate(target,profile))
  wrong=bytearray(target);wrong[0x3000]^=1;forged=copy.deepcopy(profile);forged['target_sha256']=t.sha(wrong)
  with self.assertRaises(ValueError):t.validate(bytes(wrong),forged)
  for mutate in (lambda p:p['patches'].pop(),lambda p:p['patches'][0].update(address=t.TABLES[0]+4),lambda p:p.update(original_sha256='0'*64)):
   bad=copy.deepcopy(profile);mutate(bad)
   with self.assertRaises(ValueError):t.validate(target,bad)
if __name__=='__main__':unittest.main()
