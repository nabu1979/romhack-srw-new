import tempfile
import unittest
from pathlib import Path

from build_skip_diagnostic import (OFFSET, SIGNATURE, SIGNATURE_OFFSET, build,
                                   destination, patch_boot, patch_region, verify)

ROOT = Path(__file__).resolve().parent.parent
BOOT = ROOT / 'private/inputs/main/identity/BOOT.bin'
MAP = ROOT / 'private/research/battle/main_MAP.decompressed'


class SkipDiagnosticTests(unittest.TestCase):
    def test_exact_single_operand_change(self):
        patched = patch_region(SIGNATURE)
        self.assertEqual([i for i, (a, b) in enumerate(zip(SIGNATURE, patched)) if a != b],
                         [OFFSET - SIGNATURE_OFFSET])
        self.assertEqual(patched, bytes.fromhex('8b0e009208008b010093020008'))
        self.assertEqual(0x80074046 + int.from_bytes(patched[10:12], 'little'), 0x80074048)

    def test_bad_signature_rejected(self):
        for data in (b'', SIGNATURE[:-1], b'\0' + SIGNATURE[1:]):
            with self.assertRaisesRegex(ValueError, 'signature'):
                patch_region(data)

    def test_unknown_boot_rejected(self):
        with self.assertRaisesRegex(ValueError, 'BOOT hash'):
            patch_boot(b'not an original game')

    def test_private_new_output_guard(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            private = root / 'private'
            private.mkdir()
            self.assertEqual(destination(private / 'new'), private / 'new')
            for path in (private, root / 'public', private / '../escape'):
                with self.assertRaises(ValueError):
                    destination(path)
            (private / 'link').symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                destination(private / 'link/escape')

    def test_rejected_input_has_no_output_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root) / 'private'
            root.mkdir()
            boot, mp, out = root / 'boot', root / 'map', root / 'new'
            boot.write_bytes(b'unknown')
            mp.write_bytes(b'unknown')
            with self.assertRaises(ValueError):
                build(boot, mp, out)
            self.assertFalse(out.exists())
            self.assertEqual(boot.read_bytes(), b'unknown')

    @unittest.skipUnless(BOOT.is_file() and MAP.is_file(), 'private verified originals not present')
    def test_native_all_flags_two_callers(self):
        original = BOOT.read_bytes()
        candidate, result = verify(original, MAP.read_bytes())
        self.assertEqual(len(result['cases']), 8)
        self.assertEqual(result['candidate_boot_sha256'],
                         '77e26be3ba1478cc973b03209d7d95cad6079cade07fc2fbe19a081324ad3699')
        self.assertEqual([i for i, (a, b) in enumerate(zip(original, candidate)) if a != b], [OFFSET])
        self.assertTrue(all(c['condition_equal'] and c['native_return_executed']
                            for c in result['cases']))
        with self.assertRaisesRegex(ValueError, 'MAP hash'):
            verify(original, b'unknown map')


if __name__ == '__main__':
    unittest.main()
