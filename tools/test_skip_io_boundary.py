# SPDX-License-Identifier: MIT
"""Bounded v002 branch/return audit, not total CD-I/O or gameplay measurement."""
import unittest
import skip_single_press_v2 as core
import test_single_press_v2_anchors as anchors
from verify_battle_guard import DISPATCH, run_to
from resident_loader import ORIGINAL_SHA, sha

READERS = (0x80032A18, 0x80032A8C, 0x80032AF8, 0x80032BBC,
           0x800DC570, 0x800BE888, 0x800BE828)


def check_boundaries():
    anchors.AnchorTests.setUpClass()
    assert sha(anchors.AnchorTests.boot) == ORIGINAL_SHA
    assert sha(anchors.AnchorTests.mp) == '32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
    fixture = anchors.AnchorTests()
    rows = []
    for kind, caller, opcode, next_ip in (
        (core.COUNTER, 0x80116F99, 0x20, 0x80116F9A),
        (core.PLAYER, 0x80117340, 0x0F, 0x80117341),
    ):
        for valid in (0, 1):
            m = fixture.machine()
            m.put(core.STATE + core.KIND, kind)
            m.put(core.STATE + core.VALID, valid)
            m.put(core.STACK + 8, caller)
            m.put(core.STATE + core.PREFIX + 8, caller)
            m.put(core.IP, 0x80074046)
            m.put(core.OPCODE, 0x93)
            m.put(core.CONDITION, 1)
            m.pc = DISPATCH
            m.next_pc = m.pc + 4
            run_to(m, opcode if valid else 0x7F,
                   next_ip if valid else 0x8007404A)
            observed = sorted(set(m.executed).intersection(READERS))
            assert not observed
            assert not m.load_hazards
            assert (0x800B72CC in m.executed) == bool(valid)
            rows.append({
                'kind': 'counter' if kind == core.COUNTER else 'player',
                'receipt_valid': bool(valid),
                'start_operand_ip': '80074046',
                'stop_operand_ip': f'{m.get(core.IP):08X}',
                'instructions': len(m.executed),
                'stock08_executed': bool(valid),
                'observed_reader_decoder_entries': observed,
                'load_delay_hazards': len(m.load_hazards),
            })
    return rows


@unittest.skipUnless(anchors.old.BOOT.is_file() and anchors.old.MAP.is_file(),
                     'private originals unavailable')
class SkipIOBoundaryTests(unittest.TestCase):
    def test_two_callers_with_and_without_receipt(self):
        self.assertEqual(len(check_boundaries()), 4)


if __name__ == '__main__':
    unittest.main()
