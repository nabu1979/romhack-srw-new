# SPDX-License-Identifier: MIT
import copy,unittest,struct
import f_style_scatter as s
import skip_full_resident
class ContractTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.core,_=skip_full_resident.generate()
 def make(self):
  core=self.core;address=0x80200000;before=struct.unpack_from('<I',core)[0];after=before^1
  m=s.build(core,b'\0'*2048,b'\0'*2048,[(address,before,after)])
  out=bytearray(core);struct.pack_into('<I',out,0,after)
  return m,bytes(out)+b'\0'*4096
 def test_exact_patch_reconstruction(self):m,b=self.make();self.assertTrue(s.validate(m,b))
 def test_unlisted_core_edit(self):
  m,b=self.make();bad=bytearray(b);bad[9]^=1
  with self.assertRaises(ValueError):s.validate(m,bytes(bad))
 def test_overlap_and_gap_rejected(self):
  m,b=self.make()
  for field,value in [('destination',0x80300000),('file_offset',123)]:
   n=copy.deepcopy(m);n['code_extents'][2][field]=value
   with self.assertRaises(ValueError):s.validate_geometry(n)
 def test_duplicate_patch_rejected(self):
  w=struct.unpack_from('<I',self.core)[0]
  with self.assertRaises(ValueError):s.build(self.core,b'\0'*2048,b'\0'*2048,[(0x80200000,w,w)]*2)
 def test_sector_alignment_rejected(self):
  with self.assertRaises(ValueError):s.build(self.core,b'\0'*2048,b'\0'*4)
if __name__=='__main__':unittest.main()
