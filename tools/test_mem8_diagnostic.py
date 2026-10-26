import tempfile
import unittest
from pathlib import Path

from build_mem8_diagnostic import (AFTER, BEFORE, PATCH_LBA, SECTOR_OFFSET, build,
                                  destination, patch_sector, verify_difference)
from xa_sector import SYNC, address, edc, parity, regenerated, validate_sector


def sector():
    data = bytearray(2352)
    data[:12] = SYNC
    data[12:16] = address(PATCH_LBA) + b"\2"
    data[16:20] = data[20:24] = bytes([0, 0, 8, 0])
    data[24:2072] = bytes(n % 251 for n in range(2048))
    data[SECTOR_OFFSET:SECTOR_OFFSET + 4] = BEFORE
    return regenerated(data)


class DiagnosticTests(unittest.TestCase):
    def test_edc_independent_bitwise(self):
        data = bytes(range(256)) * 9
        value = 0
        for byte in data:
            value ^= byte
            for _ in range(8):
                value = (value >> 1) ^ (0xD8018001 if value & 1 else 0)
        self.assertEqual(edc(data), value.to_bytes(4, "little"))

    def test_zero_ecc(self):
        self.assertEqual(parity(bytes(2064), 86, 24, 2, 86), bytes(172))

    def test_one_instruction_and_sector_headers(self):
        original = sector()
        changed = patch_sector(original)
        self.assertEqual(changed[:24], original[:24])
        self.assertEqual(changed[SECTOR_OFFSET:SECTOR_OFFSET + 4], AFTER)
        self.assertEqual(sum(x != y for x, y in zip(original[24:2072], changed[24:2072])), 1)
        validate_sector(changed, PATCH_LBA)

    def test_wrong_instruction_rejected(self):
        data = bytearray(sector())
        data[SECTOR_OFFSET] = 3
        with self.assertRaisesRegex(ValueError, "instruction"):
            patch_sector(regenerated(data))

    def test_original_parity_corruption_rejected(self):
        for offset in (2072, 2076, 2248):
            data = bytearray(sector())
            data[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                patch_sector(data)

    def test_bad_sector_or_lba_rejected(self):
        with self.assertRaises(ValueError):
            patch_sector(sector(), PATCH_LBA + 1)
        data = bytearray(sector())
        data[18] = data[22] = 0x28
        with self.assertRaises(ValueError):
            patch_sector(data)

    def test_private_destination_no_escape_or_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "private").mkdir()
            self.assertEqual(destination(root / "private/new"), root / "private/new")
            for path in (root / "private", root / "private/../escape"):
                with self.assertRaises(ValueError):
                    destination(path)
            (root / "private/link").symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                destination(root / "private/link/escaped")

    def test_unknown_small_input_rejected_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "private"
            root.mkdir()
            a, b, out = root / "a.bin", root / "b.bin", root / "output"
            a.write_bytes(b"original")
            b.write_bytes(b"audio")
            with self.assertRaisesRegex(ValueError, "Track 1"):
                build(a, b, out)
            self.assertFalse(out.exists())
            self.assertEqual(a.read_bytes(), b"original")

    def test_full_diff_whitelist(self):
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / "a", Path(directory) / "b"
            a.write_bytes(b"abc")
            b.write_bytes(b"axc")
            self.assertEqual(verify_difference(a, b, [1]), [1])
            with self.assertRaises(ValueError):
                verify_difference(a, b, [2])
            b.write_bytes(b"axcd")
            with self.assertRaises(ValueError):
                verify_difference(a, b, [1])


if __name__ == "__main__":
    unittest.main()
