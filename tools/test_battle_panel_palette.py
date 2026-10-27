import unittest
from pathlib import Path
import battle_panel_palette as p
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'private/recovery-v012/iso-files'/p.NAME
@unittest.skipUnless(SOURCE.exists(),'verified original private archive required')
class Tests(unittest.TestCase):
 def test_only_twelve_literals_and_two_decoded_words_each(self):
  original=SOURCE.read_bytes();out,r=p.build(original)
  self.assertEqual([i for i,(a,b)in enumerate(zip(original,out))if a!=b],r['changed_packed_offsets'])
  self.assertEqual(p.validate(original,out),r)
  # Voltes animation script entry1 plus complete index and all other entries remain exact.
  self.assertEqual(len(r['changed_packed_offsets']),12)
  last=0
  for off in p.OFFSETS:
   self.assertEqual(out[last:off],original[last:off]);last=off+p.LENGTH
  self.assertEqual(out[last:],original[last:])
 def test_wrong_source_extra_edit_and_truncated_rejected(self):
  original=SOURCE.read_bytes();out,_=p.build(original)
  for raw in (original[:-1],bytes([original[0]^1])+original[1:]):
   with self.assertRaises(ValueError):p.build(raw)
  for at in (0,p.OFFSET+0x12,p.OFFSET+p.LENGTH):
   bad=bytearray(out);bad[at]^=1
   with self.assertRaises(ValueError):p.validate(original,bytes(bad))
if __name__=='__main__':unittest.main()
