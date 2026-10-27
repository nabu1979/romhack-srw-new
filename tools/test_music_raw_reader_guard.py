# SPDX-License-Identifier: MIT
"""Real native I_MASK swap+generated guard in emitted pool/reader boundary tests.
CD sector delivery remains an explicit stub; this is not native device timing.
"""
import unittest
from pathlib import Path
from native_mips import words
from test_music_raw_reader import Harness,IDLE
import music_cd_spu_idle as g
class RealGuardHarness(Harness):
 def __init__(self):
  super().__init__();m=self.m;b,_=g.generate(IDLE)
  # Harness catches IDLE as a stub, so call a tiny jump trampoline there and
  # place actual probe beyond the intercepted boundary. Override run via a
  # separate unambiguous stub address that never occurs in generated code.
  real=IDLE+0x1000;b,_=g.generate(real)
  m.code.update(words(b,real));m.memory.update({real+i:x for i,x in enumerate(b)})
  import music_raw_reader as reader,music_raw_request_native as plan
  from test_music_raw_reader import RBASE,BUSY,STATE,NBASE
  import music_raw_request_native
  from test_music_raw_reader import CAT,DIRS
  _,a=plan.generate(NBASE,STATE,CAT,DIRS,7)
  rb,ra=reader.generate(RBASE,BUSY,STATE,a.labels['entry'],self.p['entries'],real)
  m.code.update(words(rb,RBASE));m.memory.update({RBASE+i:x for i,x in enumerate(rb)})
  boot=(Path(__file__).resolve().parents[1]/'private/inputs/main/identity/BOOT.bin').read_bytes()
  import hashlib
  assert hashlib.sha256(boot).hexdigest()=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
  m.code.update(words(boot[0x4abac-0x30000+2048:0x4abc8-0x30000+2048],0x8004abac))
  for p,v in {**g.WORDS,**g.SPU_WORDS}.items():m.put(p,v)
  for p,v in g.BYTES.items():m.put(p,v,1)
  for p,v in ((0x800fe2d0,0x25),(0x1f801070,0),(0x1f8010b8,0),(0x1f8010c8,0),(0x1f8010f4,0)):m.put(p,v)
  m.put(0x1f801800,0x58,1)
  # Parent harness assertion intentionally demands unmasked copy. Permit the
  # bounded probe/native swap only; every other instruction sees original mask.
  self.inside_short_probe=lambda:real<=m.pc<real+len(b) or 0x8004abac<=m.pc<0x8004abc8

class ReaderGuardTests(unittest.TestCase):
 def test_real_short_guard_cold_warm_and_spu_busy_fallback(self):
  h=RealGuardHarness();self.assertEqual(h.run()['native'],1);self.assertEqual(h.run()['native'],0)
  h.m.put(0x1f8010c8,0x1000000);self.assertEqual(h.run()['native'],1)
  h.m.put(0x1f8010c8,0);self.assertEqual(h.run()['native'],0)
if __name__=='__main__':unittest.main()
