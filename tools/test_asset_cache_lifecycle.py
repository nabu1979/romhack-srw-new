# SPDX-License-Identifier: MIT
"""Linked cache across two declared same-MAP/VM-generation battle fixtures.
Actual input/MAP postdecode and GPU timing are separate tests, not replayed here.
"""
import unittest
from test_full_skip_lifecycle import Lifecycle,BOOT,MAP,UNIT,RECORD,DISPATCH,IP
import skip_single_press_v2 as receipt
import map_asset_decode_cache as cache
from map_asset_preflight import NATIVE,DECODED_BYTES
REPORT=[]
@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class CacheLifecycleTests(unittest.TestCase):
 def joined_commit(self,f):
  m=f.m;flag=m.get(0x800fed60,1);f.continue_to_commit()
  for _ in range(800000):
   if m.pc==DISPATCH and m.get(IP)==0x801177A8:break
   if m.pc==DISPATCH and m.get(IP)==0x80117C67:self.fail("unexpected original reconstruction")
   m.step()
  else:self.fail("join budget")
  self.assertEqual(m.get(f.addr["join_token"]),0);self.assertEqual(m.get(0x800fed60,1),flag)
 def test_cold_hit_then_warm_miss_same_map_generation(self):
  f=Lifecycle([(0x40870,250)],prompt_active=True);m=f.m
  # Existing fixture already publishes READY at the postdecode boundary.
  # Epoch1 is the matching declared boundary, not an actual input/loader replay.
  m.put(f.manifest['map_epoch_address'],1)
  gen=m.get(receipt.STATE+receipt.GEN);first=f.run()
  self.assertEqual(m.executed.count(NATIVE),5)
  self.assertEqual(m.get(f.addr['asset_cache']+cache.VALID),1)
  pristine=f.capture(f.addr['pristine'],DECODED_BYTES)
  self.joined_commit(f);self.assertEqual(m.executed.count(0x80141FB4),1)
  self.assertEqual([(m.get(UNIT+i*324)>>13)&0x1ffff for i in(1,2)],[1000,950])
  f.prepare_next_miss()
  # Native root is NOT reinitialized by every battle (source/captures audited).
  # Only the next declared receipt sequence/result changes in this fixture.
  m.put(receipt.STATE+receipt.GEN,gen);m.put(receipt.STATE+receipt.REQUEST_GEN,gen)
  second=f.run();self.assertEqual(m.executed.count(NATIVE),0)
  self.assertEqual(f.capture(f.addr['pristine'],DECODED_BYTES),pristine)
  self.assertEqual(m.get(f.addr['asset_cache']+cache.VALID),1)
  self.assertEqual(m.get(f.addr['asset_cache']+cache.BUSY),0)
  self.assertEqual(f.vram,f.original_vram);self.assertEqual(f.clut,f.expected_clut)
  self.assertEqual(f.capture(RECORD,160),f.original_results)
  self.joined_commit(f);self.assertEqual(m.executed.count(0x80141FB4),1)
  self.assertEqual([(m.get(UNIT+i*324)>>13)&0x1ffff for i in(1,2)],[1000,950])
  self.assertFalse(m.load_hazards)
  REPORT.append(dict(case='same_MAP_same_GEN_cold_hit_then_warm_MISS',core_sha256=f.manifest['code_sha256'],frames=[first,second],decoder_calls=[5,0],commit_calls=[1,1],original_postcommit_join=["801177A7","801177A7"],pristine_unchanged=True,GEN=gen,MAPepoch=1,limits='Declared sealed receipt/postdecode boundary plus explicit DMA/CLUT model; no actual input, full frame timing or CD/walltime measurement.'))
if __name__=='__main__':unittest.main()
