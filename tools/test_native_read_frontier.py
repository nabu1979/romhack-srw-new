"""Original sync-read wrapper in a synthetic model; I/O/pump explicitly stubbed.
No actual CD/BIOS read, byte-count or media-completion verification is claimed.
"""
import unittest
from pathlib import Path
from native_mips import Machine, words
from resident_loader import ORIGINAL_SHA, sha

BOOT = Path(__file__).resolve().parent.parent / 'private/inputs/main/identity/BOOT.bin'


@unittest.skipUnless(BOOT.is_file(), 'private verified BOOT unavailable')
class NativeReadFrontierTests(unittest.TestCase):
    def run_wrapper(self, busy, pending_polls=0):
        boot = BOOT.read_bytes()
        self.assertEqual(sha(boot), ORIGINAL_SHA)
        regs = [0x12340000 + i for i in range(32)]
        regs[0], regs[4], regs[5] = 0, 8, 0x80190000
        regs[29], regs[31] = 0x801FF000, 0x81234560
        m = Machine(words(boot[2048:], 0x80030000), 0x80032A18, regs)
        m.put(0x800785EC, busy)
        calls = []
        polls = 0
        for _ in range(1000):
            if m.pc == regs[31]:
                break
            if m.pc in (0x80032C08, 0x80032DA0, 0x8004BA04):
                self.assertIsNone(m.pending_load)
                calls.append(m.pc)
                if m.pc == 0x80032C08:
                    self.assertEqual(m.r[4:8], [8, 0x80190000, 0, 0])
                    request = m.get(m.r[29] + 0x10)
                    self.assertEqual(request, m.r[29] + 0x18)
                    m.put(request + 0x10, 0x80190000)  # Adjusted destination, NOT size.
                if m.pc == 0x80032DA0:
                    polls += 1
                    m.r[2] = 2 if polls <= pending_polls else 5
                m.pc, m.next_pc = m.r[31], m.r[31] + 4
            else:
                m.step()
        else:
            self.fail('instruction budget')
        self.assertEqual((m.r[16], m.r[29], m.r[31]), (regs[16], regs[29], regs[31]))
        self.assertFalse(m.load_hazards)
        return m, calls, polls

    def test_busy_returns_zero_without_setup_or_pump(self):
        m, calls, _ = self.run_wrapper(1)
        self.assertEqual(m.r[2], 0)
        self.assertEqual(calls, [])

    def test_complete_returns_destination_not_byte_count(self):
        for pending in (0, 2):
            m, calls, polls = self.run_wrapper(0, pending)
            self.assertEqual(m.r[2], 0x80190000)
            self.assertEqual(polls, pending + 1)
            self.assertEqual(calls.count(0x8004BA04), pending)
            self.assertIn(0x80032A68, m.executed)


if __name__ == '__main__':
    unittest.main()
