# SPDX-License-Identifier: MIT
import struct
import unittest
from pathlib import Path
from native_mips import Machine, words
from resident_loader import ORIGINAL_SHA, sha
from skip_core import (ENTRY, HOOK, PREIMAGE, IP, OPCODE, DEPTH, STACK,
                       OVERLAY, HELD, CONDITION, FRAME, generate, contract)

ROOT = Path(__file__).resolve().parent.parent
BOOT = ROOT / 'private/inputs/main/identity/BOOT.bin'
MAP = ROOT / 'private/research/battle/main_MAP.decompressed'
RETURN = 0x81234560


def run(m):
    for _ in range(500):
        if m.pc == RETURN:
            return m
        m.step()
    raise AssertionError('instruction budget')


def logical(memory, sp):
    return {a: v for a, v in memory.items() if not sp - FRAME <= a < sp}


class CoreTests(unittest.TestCase):
    def test_codegen_and_reject_unknown(self):
        blob, asm = generate()
        self.assertLessEqual(len(blob), 65536)
        self.assertEqual(asm.base, ENTRY)
        with self.assertRaisesRegex(ValueError, 'BOOT hash'):
            contract(b'unknown', b'unknown')

    @unittest.skipUnless(BOOT.is_file(), 'private original unavailable')
    def test_native_positive_and_fallback(self):
        boot = BOOT.read_bytes()
        self.assertEqual(sha(boot), ORIGINAL_SHA)
        off = 2048 + HOOK - 0x80030000
        self.assertEqual(struct.unpack_from('<II', boot, off), PREIMAGE)
        native = words(boot[off:off + 0x58], HOOK)
        core, _ = generate()
        code = dict(native)
        code.update(words(core, ENTRY))
        code[HOOK], code[HOOK + 4] = (2 << 26) | ((ENTRY >> 2) & 0x3FFFFFF), 0
        cases = [dict(name='match'), dict(name='depth1', depth=1),
                 dict(name='depth16', depth=16), dict(name='extraheld', held=0x180),
                 dict(name='unsupportedcaller', top=0x80117340),
                 dict(name='depth0', depth=0), dict(name='depth17', depth=17),
                 dict(name='negative_depth', depth=0xFFFFFFFF),
                 dict(name='overlay', overlay=2), dict(name='opcode', opcode=0x92),
                 dict(name='IP', ip=0x80074060), dict(name='button', held=0),
                 dict(name='otherbutton', held=0x40), dict(name='condition', condition=0xA5A50000)]
        for case in cases:
            with self.subTest(case=case['name']):
                regs = [(0x13400000 + i * 0x101) for i in range(32)]
                regs[0], regs[29], regs[31] = 0, 0x801FF000, RETURN
                orig = Machine(native, HOOK, regs)
                values = dict(ip=0x80074046, opcode=0x93, depth=3, overlay=1,
                              held=0x80, condition=0xA5A50001, top=0x80116F99)
                values.update({k: v for k, v in case.items() if k != 'name'})
                for addr, key in [(IP,'ip'), (OPCODE,'opcode'), (DEPTH,'depth'),
                                  (OVERLAY,'overlay'), (HELD,'held'), (CONDITION,'condition')]:
                    orig.put(addr, values[key])
                for i in range(16): orig.put(STACK + i * 4, 0x80116500 + i * 4)
                if 1 <= values['depth'] <= 16:
                    orig.put(STACK + 4 * (values['depth'] - 1), values['top'])
                orig.put(values['ip'], 3, 2)
                for a in range(0x800FED60, 0x800FEE60): orig.put(a, a & 255, 1)
                before = dict(orig.memory)
                patched = Machine(code, HOOK, regs)
                patched.memory = dict(before)
                match = case['name'] in ('match', 'depth1', 'depth16', 'extraheld')
                # Expected native outputs of displacement2. No changes to other
                # game data are allowed; this is only a reference model operand.
                if match: orig.put(values['ip'], 2, 2)
                run(orig); run(patched)
                if match: orig.put(values['ip'], 3, 2)
                self.assertEqual(patched.r, orig.r)
                self.assertEqual(logical(patched.memory, regs[29]), logical(orig.memory, regs[29]))
                self.assertEqual(patched.get(CONDITION), values['condition'])
                self.assertEqual(patched.get(DEPTH), values['depth'])
                self.assertFalse(patched.load_hazards)
                self.assertEqual((patched.lo, patched.hi), (orig.lo, orig.hi))
                for address, size, value in patched.writes:
                    self.assertTrue(regs[29]-FRAME <= address < regs[29] or address == IP)
                self.assertEqual(patched.get(IP), 0x80074048 if match else orig.get(IP))
                self.assertEqual({a: patched.memory[a] for a in before if a not in range(IP, IP+4)},
                                 {a: v for a,v in before.items() if a not in range(IP, IP+4)})

    @unittest.skipUnless(BOOT.is_file() and MAP.is_file(), 'private originals unavailable')
    def test_native_vm_stock_return_and_contract(self):
        from verify_battle_guard import create, run_to
        from build_mem8_diagnostic import BOOT_OFFSET, BEFORE, AFTER
        original = BOOT.read_bytes()
        mp = MAP.read_bytes()
        self.assertEqual(sha(original), ORIGINAL_SHA)
        self.assertEqual(sha(mp), '32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab')
        target = bytearray(original)
        self.assertEqual(target[BOOT_OFFSET:BOOT_OFFSET+4], BEFORE)
        target[BOOT_OFFSET:BOOT_OFFSET+4] = AFTER
        core, c = contract(original, bytes(target))
        self.assertEqual(c['aux_base'], ENTRY)
        self.assertIsNone(c['init_entry'])
        self.assertEqual(c['metadata_ranges'], [])
        self.assertEqual(len(c['patches']), 2)
        bad = bytearray(target); bad[-1] ^= 1
        with self.assertRaises(ValueError): contract(original, bad)
        m = create(original[2048:], mp, 0x93, 0x80074046)
        m.put(OVERLAY, 1); m.put(HELD, 0x80)
        m.code.update(words(core, ENTRY))
        for address, before, after in c['patches']:
            self.assertEqual(m.code[address], before)
            m.code[address] = after
        flags = bytes(m.get(0x800FED60+i,1) for i in range(256))
        stack = bytes(m.get(STACK+i,1) for i in range(16))
        run_to(m, 0x20, 0x80116F9A)
        self.assertIn(0x800B72CC, m.executed)  # stock08, not our stack manipulation
        self.assertEqual(m.get(DEPTH), 2)
        self.assertEqual(m.get(CONDITION), 0xA5A5A5A1)
        self.assertEqual(flags, bytes(m.get(0x800FED60+i,1) for i in range(256)))
        self.assertEqual(stack, bytes(m.get(STACK+i,1) for i in range(16)))
        self.assertFalse(m.load_hazards)
        # This reaches the following VM instruction only. No damage calculation,
        # animation, result commit, reward or RNG execution is claimed here.

if __name__ == '__main__': unittest.main()
