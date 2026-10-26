import struct
import unittest

from native_mips import Machine, words
from verify_lzb_native import verify
from verify_battle_guard import run as verify_battle_guard


class NativeModelTests(unittest.TestCase):
    def run_words(self, instructions, registers=None, memory=None):
        pc, stop = 0x80010000, 0x80FFFFF0
        registers = list(registers or [0] * 32)
        registers[31] = stop
        machine = Machine(words(struct.pack("<" + "I" * len(instructions), *instructions), pc), pc, registers)
        for address, value in (memory or {}).items():
            machine.put(address, value, 1)
        for _ in range(100):
            if machine.pc == stop:
                return machine
            machine.step()
        self.fail("primitive instruction budget exceeded")

    def test_sllv_masks_shift_and_result(self):
        registers = [0] * 32
        registers[8], registers[9] = 0x80000001, 35
        machine = self.run_words([0x01285004, 0x03E00008, 0], registers)
        self.assertEqual(machine.r[10], 8)
        self.assertEqual(machine.r[0], 0)

    def test_sllv_obeys_pending_load_delay(self):
        registers = [0] * 32
        registers[4], registers[8], registers[9] = 0x80020000, 1, 1
        machine = self.run_words([0x90890000, 0x01285004, 0x01285804, 0x03E00008, 0],
                                 registers, {0x80020000: 3})
        self.assertEqual((machine.r[10], machine.r[11]), (2, 8))
        self.assertEqual(machine.load_hazards, [(0x80010004, 9)])

    def test_load_delay(self):
        registers = [0] * 32
        registers[4], registers[8] = 0x80020000, 99
        machine = self.run_words([0x90880000, 0x01004821, 0x01005021, 0x03E00008, 0],
                                 registers, {0x80020000: 7})
        self.assertEqual((machine.r[9], machine.r[10]), (99, 7))
        self.assertEqual(machine.load_hazards, [(0x80010004, 8)])

    def test_branch_delay(self):
        machine = self.run_words([0x10000002, 0x24080001, 0x24080002, 0x25080004, 0x03E00008, 0])
        self.assertEqual(machine.r[8], 5)
        self.assertEqual(machine.executed, [0x80010000, 0x80010004, 0x8001000C, 0x80010010, 0x80010014])

    def test_write_cancels_pending_load(self):
        registers = [0] * 32
        registers[4] = 0x80020000
        machine = self.run_words([0x90880000, 0x24080003, 0x01004821, 0x03E00008, 0],
                                 registers, {0x80020000: 7})
        self.assertEqual((machine.r[8], machine.r[9]), (3, 3))

    def test_unknown_boot_rejected_before_execution(self):
        with self.assertRaisesRegex(ValueError, "unrecognized BOOT"):
            verify(b"not a known boot", b"")

    def test_battle_guard_unknown_boot_rejected(self):
        with self.assertRaisesRegex(ValueError, "unrecognized main BOOT"):
            verify_battle_guard(b"not a known boot", b"")


if __name__ == "__main__":
    unittest.main()
