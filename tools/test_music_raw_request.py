# SPDX-License-Identifier: MIT
import unittest
from music_raw_request import normalize
class RequestTests(unittest.TestCase):
 def req(self,**kw):
  p=dict(issuer=0x8003420C,file=12,destination=0x80190000,offset=482451,length=24110,file_size=800000,media_epoch=0,revision=1,tuples={(12,482451,24110)})
  p.update(kw);return normalize(**p)
 def test_native_unaligned_contract(self):
  r=self.req();self.assertEqual((r.raw_offset,r.span,r.result),(481280,26624,0x80190493))
  # Different original staging uses the same immutable key, not an SDK pointer.
  s=self.req(destination=0x801A0000);self.assertEqual(r.key,s.key);self.assertNotEqual(r.result,s.result)
  self.assertNotEqual(r.key,self.req(media_epoch=1).key);self.assertNotEqual(r.key,self.req(revision=2).key)
 def test_failclosed_unknown_and_overflow(self):
  for k,v in [('issuer',0x800343A0),('file',13),('destination',0x801FFFFC),('destination',0x80200000),('destination',0x80190001),('offset',-1),('offset',0xffffffff),('length',0),('length',0xffffffff),('file_size',500000),('media_epoch',0xffffffff),('revision',0)]:
   with self.subTest(k=k,v=v):self.assertIsNone(self.req(**{k:v}))
  self.assertIsNone(self.req(tuples=set()))
 def test_padding_is_not_logical_content(self):
  r=normalize(0x80034248,13,0x80190000,2000,100,file_size=2100,media_epoch=7,revision=5,tuples={(13,2000,100)})
  self.assertEqual((r.raw_offset,r.span,r.result),(0,4096,0x801907D0))
if __name__=='__main__':unittest.main()
