# SPDX-License-Identifier: MIT
"""MAP readiness blocks both inputs and stale transfer; native ABI test only."""
import unittest
from native_mips import words
import test_mapped_final_prompt_adapter as aa
BASE,STATE=aa.BASE,aa.STATE
import test_mapped_prompt_receipt_bridge as bb
import mapped_final_prompt_adapter as n
import mapped_prompt_receipt_bridge as b
import skip_single_press_v2 as o
from test_player_decision_boundary import BOOT,MAP
READY=0x80211A04

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class ReadyTests(unittest.TestCase):
    def test_both_native_prompts_require_ready_on_release_and_press(self):
        aa.AdapterTests.setUpClass();helper=aa.AdapterTests();blob,asm=n.generate(BASE,STATE,ready_address=READY)
        helper.asm=asm
        for kind in(n.PLAYER,n.COUNTER):
            m=helper.machine(kind);m.code.update(words(blob,BASE));m.put(READY,0)
            helper.sample(m,kind,0,0);self.assertEqual(m.get(STATE+n.ARMED),0)
            m.put(READY,1);helper.sample(m,kind,0,0);self.assertEqual(m.get(STATE+n.ARMED),1)
            m.put(READY,0);helper.sample(m,kind,0x80,0x80)
            self.assertEqual(m.get(STATE+n.ARMED),0);self.assertEqual(m.get(STATE+n.EVENT),0)
            m.put(READY,1);helper.sample(m,kind,0,0);helper.sample(m,kind,0x80,0x80,expect_accept=True)
            self.assertEqual(m.get(STATE+n.EVENT),kind)
    def test_bridge_clears_old_receipt_and_new_event_on_readiness_loss(self):
        bb.BridgeTests.setUpClass();helper=bb.BridgeTests()
        blob,asm=b.generate(0x80208000,STATE,o.STATE,helper.helper.asm.labels,helper.oldasm.labels,ready_address=READY)
        for kind in(n.PLAYER,n.COUNTER):
            m=helper.machine(kind);m.code.update(words(blob,0x80208000));m.put(READY,0)
            m.put(o.STATE+o.VALID,1);m.put(o.STATE+o.STAGE,3);m.put(STATE+n.EVENT,kind);m.put(STATE+n.ARMED,1)
            helper.dispatch(m,0x93,0x80074046)
            self.assertEqual(m.get(o.STATE+o.VALID),0);self.assertEqual(m.get(o.STATE+o.STAGE),0)
            self.assertEqual(m.get(STATE+n.EVENT),0);self.assertEqual(m.get(STATE+n.ARMED),0)
if __name__=='__main__':unittest.main()
