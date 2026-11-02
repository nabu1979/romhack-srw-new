# SPDX-License-Identifier: MIT
"""Original CPU/raster synthetic regression, not GPU or live-game evidence.

The partial-raster case stubs glyph pixels to expose its exact write footprint.
The initializer case executes original glyph/raster instructions with original
WN font data; BIOS memory primitives and GPU enqueue remain explicit services.
"""
import hashlib
import os
import struct
import unittest
from pathlib import Path
from collections import defaultdict
from native_mips import Machine, words, signed

BOOT = Path(os.environ.get('NEW_ORIGINAL_BOOT', str(
    Path(__file__).resolve().parents[1] / 'private/inputs/main/identity/BOOT.bin')))
STOP = 0x81234560

class RasterMachine(Machine):
    def step(self):
        w = self.code[self.pc]
        if w >> 26 == 0 and w & 63 == 7:
            if self.pending_load is not None:
                raise AssertionError('SRAV load boundary')
            self.r[w >> 11 & 31] = signed(self.r[w >> 16 & 31]) >> (self.r[w >> 21 & 31] & 31) & 0xffffffff
            self.executed.append(self.pc)
            self.pc, self.next_pc = self.next_pc, self.next_pc + 4
        else:
            super().step()

class SurfaceOverlapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not BOOT.is_file():
            raise unittest.SkipTest('private original BOOT required')
        cls.raw = BOOT.read_bytes()
        assert hashlib.sha256(cls.raw).hexdigest() == '72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'

    def test_original_vab32_raw_span_overlaps_window_zero_surface(self):
        offset, size = struct.unpack_from('<II', self.raw, 2048 + 0x80086568 - 0x80030000 + 32 * 8)
        span = ((offset % 2048 + size + 2047) // 2048) * 2048
        self.assertEqual((offset, size, span), (0x55c4a0, 0x401b0, 0x40800))
        self.assertEqual(0x80190000 + span, 0x801d0800)
        # Native0F/00 and0F/01 establish the scratch base, not an assumed address.
        for entry in (0x800c037c, 0x800c0390):
            regs = [0] * 32
            regs[31] = STOP
            m = Machine(words(self.raw[2048:], 0x80030000), entry, regs)
            for _ in range(10):
                if m.pc == STOP:
                    break
                m.step()
            self.assertEqual(m.pc, STOP)
            self.assertEqual(m.get(0x80115eec), 0x80190000)

    def test_native_partial_raster_uploads_untouched_top_row(self):
        regs = [0] * 32
        regs[29], regs[31] = 0x801ff000, STOP
        m = Machine(words(self.raw[2048:], 0x80030000), 0x800d6c64, regs)
        m.memory.update({0x80030000 + i: v for i, v in enumerate(self.raw[2048:])})
        for start, size in ((0x801fe000, 8192), (0x801c0000, 131072)):
            m.memory.update({start + i: 0xa5 for i in range(size)})
        record = 0x800f83e4
        for i in range(0x11e4):
            m.put(record + i, 0, 1)
        m.put(record, 0x008b0005)
        m.put(record + 2, 0x8b, 2)
        m.put(0x80102898, 255, 1)
        m.put(0x800fe09c, 0, 1)
        # Native action3 exact dirty rectangle, E2C64..88.
        for i, v in enumerate((1, 1, 0x26, 0xc)):
            m.put(record + 0x11e0 + i, v, 1)
        calls = []
        for _ in range(100000):
            if m.pc == 0x800d761c:
                dst = m.r[5]
                calls.append(dst)
                # Explicit glyph decoder boundary: exact footprint, synthetic pixels.
                for y in range(8):
                    for x in range(8):
                        m.put(dst + y * 256 + x, 0x11, 1)
                m.pc = m.r[31]
                m.next_pc = m.pc + 4
            elif m.pc == 0x80052150:
                source = m.r[5]
                rect = tuple(m.get(m.r[4] + 2 * i, 2) for i in range(4))
                self.assertEqual(source, 0x801c0000)
                self.assertEqual(rect[2:], (128, 256))
                self.assertTrue(calls)
                self.assertGreaterEqual(min(calls), 0x801c0800)
                self.assertEqual(bytes(m.get(source + i, 1) for i in range(2048)), b'\xa5' * 2048)
                self.assertFalse(m.load_hazards)
                return
            else:
                m.step()
        self.fail('first full-surface native upload not reached')

    def test_native_action_zero_rebuilds_corrupted_full_header(self):
        # Original WN4b font registration and synthetic window0, no supplied state.
        regs = [0] * 32
        regs[29], regs[31] = 0x801ff000, STOP
        m = RasterMachine(words(self.raw[2048:], 0x80030000), 0x800dfdf4, regs)
        m.memory = defaultdict(int, {0x80030000 + i: v for i, v in enumerate(self.raw[2048:])})
        rec = 0x800f83e4
        m.put(rec, 0x008b0004)
        m.put(rec + 4, 0x79c0008f)
        m.put(rec + 8, 0x10b)
        m.put(0x800fdc48, 0x802a0000)
        m.put(0x802a0000, 0x0c00, 2)
        m.put(0x800fe2d4, 0x800b0da0)
        m.put(0x800fe2d8, 1)
        m.put(0x800fe2de, 122, 2)
        for i in range(131072):
            m.put(0x801c0000 + i, 0xa5, 1)
        uploads = []
        for _ in range(700000):
            if m.pc == STOP:
                break
            if m.pc == 0x80052150:
                uploads.append((m.r[5], tuple(m.get(m.r[4] + 2 * j, 2) for j in range(4))))
                m.r[2] = 0
                m.pc = m.r[31]
                m.next_pc = m.pc + 4
            elif m.pc == 0xa0:
                dst, src, n = m.r[4:7]
                fn = m.r[9]
                if fn == 0x2b:
                    for j in range(n):
                        m.put(dst + j, src & 255, 1)
                elif fn == 0x2a:
                    buf = [m.get(src + j, 1) for j in range(n)]
                    for j, v in enumerate(buf):
                        m.put(dst + j, v, 1)
                else:
                    self.fail('unmodeled BIOS ' + hex(fn))
                m.r[2] = dst
                m.pc = m.r[31]
                m.next_pc = m.pc + 4
            else:
                m.step()
        else:
            self.fail('native initializer budget')
        self.assertEqual(uploads, [(0x801c0000, (704, 0, 128, 256)), (0x801d0000, (960, 0, 32, 256))])
        self.assertEqual(tuple(m.get(rec + 0x11e0 + i, 1) for i in range(4)), (0, 0, 40, 28))
        header = bytes(m.get(0x801c0000 + i, 1) for i in range(2048))
        self.assertEqual(set(header), {2, 4, 6, 7, 8, 9, 10, 11, 12})
        self.assertNotIn(0xa5, header)
        self.assertEqual(m.get(rec) & 1, 0)
        self.assertFalse(m.load_hazards)
        # Three intercepted service boundaries are model steps, not CPU opcodes.
        self.assertEqual(_, 568269)
        self.assertEqual(len(m.executed), 568266)

if __name__ == '__main__':
    unittest.main()
