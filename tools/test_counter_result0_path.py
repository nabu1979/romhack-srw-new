# SPDX-License-Identifier: MIT
"""Counter result0 native wait/choice path, with existing enumerated UI stubs."""
import unittest
from verify_battle_guard import DISPATCH,run_to
from test_single_press_vm_path import BOOT,MAP,check_confirmation_path
import skip_single_press_v2 as c

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class CounterResultZeroTests(unittest.TestCase):
    def test_no_input_result0_reaches_native08_without_reconfirmation(self):
        m,r=check_confirmation_path(BOOT.read_bytes(),MAP.read_bytes(),result_byte=0,core_module=c)
        self.assertEqual(m.get(c.STATE+c.VALID),1)
        self.assertEqual(m.get(c.STATE+c.STAGE),1)
        self.assertEqual(m.get(c.STATE+c.KIND),c.COUNTER)
        self.assertIn((0x2A,0x80117524),r['boundaries'])
        self.assertIn((8,0x8011754F),r['boundaries'])
        self.assertEqual(r['boundaries'][-1],(0x39,0x80116F8E))
        self.assertNotIn((0x0E,0x801174C9),r['boundaries'])
        self.assertFalse(m.load_hazards)

    def test_native_input_test_circle_none_cancel_targets(self):
        for button,expected in [(0x20,(0x0E,0x8011754C)),(0,(0x0E,0x8011754C)),
                                (0x40,(0x2A,0x8011752D))]:
            with self.subTest(button=hex(button)):
                m,r=check_confirmation_path(BOOT.read_bytes(),MAP.read_bytes(),result_byte=0,core_module=c)
                # Reconstruct the same accepted counter confirmation stack at
                # the later input-test boundary, without emulating unit tests.
                m.put(c.DEPTH,3);m.put(c.STACK+8,0x80116F71)
                m.put(c.OPCODE,0x2A);m.put(c.IP,0x80117524);m.put(0x800FE030,button)
                m.pc=DISPATCH;m.next_pc=m.pc+4
                run_to(m,*expected)
                self.assertEqual(m.get(c.STATE+c.VALID),1)
                self.assertFalse(m.load_hazards)
        # If both native unit checks return0, script sets result1 then returns
        # to the menu at174C8; that is explicitly a new confirmation cycle.
        data=MAP.read_bytes();base=0x80116370
        for operand,target in [(0x8011752E,0x80117532),(0x80117534,0x80117538),
                               (0x8011753B,0x801174C8)]:
            self.assertEqual(operand+int.from_bytes(data[operand-base:operand-base+2],'little',signed=True),target)

if __name__=='__main__':unittest.main()
