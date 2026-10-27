"""Media-only EX-style 8.3 boot identity; runtime binaries stay unchanged."""
import unittest
import new_media as m
from test_new_media import root

class Tests(unittest.TestCase):
 def test_new_identity_root_and_geometry(self):
  e,end=m.new_extent_layout(bytes(65536),boot_filename='SRWNEW.EXE')
  self.assertEqual(e,{'SRWNEW.EXE':(276270,38912),'NEWCORE.BIN':(276289,65536)})
  old=root();new,used=m.root_edit(old,e,39)
  a={r['id']:b for b,r in m.records(old)};b={r['id']:r for _,r in m.records(new)}
  self.assertIn(b'SRWNEW.EXE;1',b);self.assertNotIn(b'NEWBOOT.EXE;1',b)
  self.assertEqual(b[b'SYSTEM.CNF;1']['size'],39)
  self.assertEqual(b[b'SRWNEW.EXE;1']['size'],38912)
  for raw,r in m.records(new):
   if r['id'] in a and r['id']!=b'SYSTEM.CNF;1':self.assertEqual(raw,a[r['id']])
  self.assertLessEqual(used,2048);self.assertEqual(end,276321)
 def test_legacy_identity_retained(self):
  e,_=m.new_extent_layout(bytes(65536));self.assertIn('NEWBOOT.EXE',e)
  self.assertEqual(m.validate_boot_filename('SRWNEW.EXE').replace('.',''),'SRWNEWEXE')
 def test_unknown_long_colliding_names_rejected(self):
  for n in ('SRWNEWMOD.EXE','SLPS_005.50','NEWCORE.BIN','SRWNEW/EXE','OTHER.EXE'):
   with self.assertRaises(ValueError):m.new_extent_layout(bytes(65536),boot_filename=n)
  with self.assertRaises(ValueError):m.root_edit(root(),{'NEWBOOT.EXE':(100,1),'SRWNEW.EXE':(101,1)},39)
if __name__=='__main__':unittest.main()
