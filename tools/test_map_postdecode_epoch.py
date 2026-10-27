# SPDX-License-Identifier: MIT
"""Epoch opt-in regression: real original decoder; CD/FlushCache model services.

Busy/reentrant entry is exercised at the hook boundary, not concurrent hardware.
No assertion about actual decoder failure recovery or I-cache coherency is made.
"""
import hashlib
import unittest
from unittest.mock import patch
import map_postdecode_hook as p
import test_map_postdecode_hook as original_tests
from test_map_postdecode_hook import STOP, SP

class EpochNativeTests(original_tests.NativeTests):
    def machine(self,patched=True,current=2):
        original=p.generate
        with patch.object(p,'generate',side_effect=lambda **kw:original(enable_epoch=True,**kw)):
            return super().machine(patched,current)

    def test_epochs_follow_actual_decode_not_same_map_loader(self):
        m,a=self.machine()
        self.assertEqual(self.run_loader(m,a)[0],(1,1,1))
        self.assertEqual(m.get(p.STATE+p.EPOCH),1)
        m.pc=0x800BE828;m.next_pc=m.pc+4;m.r[31]=STOP
        self.assertEqual(self.run_loader(m,a)[0],(0,0,0))
        self.assertEqual(m.get(p.STATE+p.EPOCH),1)
        m.put(0x8010289C,2)
        m.pc=0x800BE828;m.next_pc=m.pc+4;m.r[31]=STOP
        self.assertEqual(self.run_loader(m,a)[0],(1,1,1))
        self.assertEqual(m.get(p.STATE+p.EPOCH),2)

    def test_failed_postdecode_still_advances(self):
        m,a=self.machine();m.put(p.STATE+p.EPOCH,19)
        self.assertEqual(self.run_loader(m,a,corrupt_output=True)[0],(1,1,0))
        self.assertEqual(m.get(p.STATE+p.EPOCH),20)
        self.assertEqual(m.get(p.STATE+p.READY),0)

    def test_busy_entry_runs_native_once_and_invalidates(self):
        m,a=self.machine();m.put(p.STATE+p.EPOCH,9);m.put(p.STATE+p.BUSY,1)
        self.assertEqual(self.run_loader(m,a)[0],(1,1,0))
        self.assertEqual(m.get(p.STATE+p.EPOCH),10)
        self.assertEqual(m.get(p.STATE+p.BUSY),1)
        self.assertEqual(m.get(p.STATE+p.READY),0)

    def test_nested_entry_invalidates_before_decoder_can_fail_or_return(self):
        m,a=self.machine();m.pc=a.labels['entry'];m.next_pc=m.pc+4
        m.r[31]=p.RETURN;m.r[4]=p.SOURCE;m.r[5]=p.DESTINATION
        m.r[2]=p.SOURCE;m.r[16]=1
        for expected in (1,2):
            while m.pc!=p.NATIVE:m.step()
            self.assertEqual(m.get(p.STATE+p.EPOCH),expected)
            self.assertEqual(m.get(p.STATE+p.READY),0)
            # Simulated recursive entry before the suspended decoder executes.
            # Uses a second ordinary stack frame, never manufactures completion.
            if expected==1:
                m.pc=a.labels['entry'];m.next_pc=m.pc+4
        self.assertEqual(m.get(p.STATE+p.BUSY),1)
        self.assertFalse(m.load_hazards)

    def test_explicit_decoder_failure_return_fixture(self):
        m,a=self.machine();m.pc=a.labels['entry'];m.next_pc=m.pc+4
        m.r[31]=p.RETURN;m.r[4]=p.SOURCE;m.r[5]=p.DESTINATION
        m.r[2]=p.SOURCE;m.r[16]=1
        while m.pc!=p.NATIVE:m.step()
        self.assertEqual(m.get(p.STATE+p.EPOCH),1)
        # Explicit failure-return boundary fixture, NOT real malformed-stream
        # decoding: original decoder has no bounded malformed-input contract.
        m.r[2]=0;m.pc=m.r[31];m.next_pc=m.pc+4
        while m.pc!=p.RETURN:m.step()
        self.assertEqual(m.r[2],0)
        self.assertEqual(m.get(p.STATE+p.READY),0)
        self.assertEqual(m.get(p.STATE+p.BUSY),0)
        self.assertFalse(m.load_hazards)

    def test_saturation_and_init(self):
        for epoch in (0xFFFFFFFE,0xFFFFFFFF):
            m,a=self.machine();m.put(p.STATE+p.EPOCH,epoch)
            self.assertEqual(self.run_loader(m,a)[0],(1,1,1))
            self.assertEqual(m.get(p.STATE+p.EPOCH),0xFFFFFFFF)
        m.pc=a.labels['init'];m.next_pc=m.pc+4;m.r[31]=STOP
        while m.pc!=STOP:m.step()
        self.assertEqual(m.get(p.STATE+p.EPOCH),0)

    def test_complete_native_globals_and_registers(self):
        baseline,ba=self.machine(False);_,expected=self.run_loader(baseline,ba)
        m,a=self.machine();_,actual=self.run_loader(m,a)
        self.assertEqual(actual,expected)
        self.assertEqual(m.r,baseline.r)
        self.assertEqual((m.hi,m.lo),(baseline.hi,baseline.lo))
        # Exact original decoder output/globals except intentional MAP hook,
        # own metadata, and dead ordinary stack slots.
        excluded=lambda x:(p.STATE<=x<p.STATE+p.STATE_BYTES or SP-2048<=x<SP or p.PATCH<=x<p.PATCH+8)
        self.assertEqual({x:v for x,v in m.memory.items() if not excluded(x) and not p.BASE<=x<0x80210000},
                         {x:v for x,v in baseline.memory.items() if not excluded(x) and not p.BASE<=x<0x80210000})

class EpochBuilderTests(unittest.TestCase):
    def test_disabled_is_byte_identical(self):
        self.assertEqual(hashlib.sha256(p.generate()[0]).hexdigest(),
                         '6254de927f04b9ee4fff49f41da4c7850a6c390fe565dc8bceb6a1a3ebd7d222')
        self.assertEqual(p.generate()[0],p.generate(enable_epoch=False)[0])
        self.assertNotEqual(p.generate()[0],p.generate(enable_epoch=True)[0])

if __name__=='__main__':unittest.main()
