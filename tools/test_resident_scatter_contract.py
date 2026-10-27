# SPDX-License-Identifier: MIT
"""Pure manifest/copy model tests, not proof of production loader support."""
import copy
import unittest
import resident_scatter_contract as s


class ScatterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = bytes(range(256)) * 256
        cls.ext = bytes((i * 7 + 3) & 255 for i in range(4096))
        cls.image = cls.core + cls.ext
        cls.manifest = s.build(cls.core, cls.ext, metadata_bytes=256, payload_bytes=18 * 2048)

    def test_exact_legacy_gap_and_three_chunks(self):
        m = self.manifest
        self.assertTrue(s.validate(m, self.image))
        self.assertEqual([c['size'] for c in m['chunks']], [32768, 32768, 4096])
        self.assertEqual([c['destination'] for c in m['chunks']], [s.BASE, s.BASE + 32768, s.EXT_BASE])
        self.assertFalse(m['production_supported'])

    def test_cold_model_preserves_code_and_unowned_memory(self):
        memory = {0x80100000: 99, s.RAM_END - 1: 88, s.EXT_BASE - 1: 77}
        before = dict(memory)
        out = s.copy_and_initialize_model(self.manifest, self.image, memory)
        self.assertEqual(memory, before)
        self.assertEqual(out[0x80100000], 99)
        self.assertEqual(out[s.RAM_END - 1], 88)
        self.assertEqual(bytes(out[s.BASE + i] for i in range(len(self.core))), self.core)
        self.assertEqual(bytes(out[s.EXT_BASE + i] for i in range(len(self.ext))), self.ext)
        for lo, hi in self.manifest['zero_ranges']:
            self.assertFalse(any(out[p] for p in range(lo, hi)))
        writes = set(out) - set(before)
        owned = [(e['destination'], e['destination'] + e['size']) for e in self.manifest['code_extents']] + self.manifest['zero_ranges']
        self.assertTrue(all(any(lo <= p < hi for lo, hi in owned) for p in writes))

    def test_reject_geometry_aliases_truncation_crc_and_claims(self):
        mutations = [
            lambda m: m['code_extents'][0].update(destination=s.BASE + 4),
            lambda m: m['code_extents'][1].update(destination=s.OLD_ZERO[0]),
            lambda m: m['code_extents'][1].update(file_offset=65532),
            lambda m: m['code_extents'][1].update(size=s.EXT_MAX + 4),
            lambda m: m['chunks'][2].update(destination=s.BASE),
            lambda m: m['chunks'][0].update(size=32772),
            lambda m: m['chunks'][1].update(file_offset=32764),
            lambda m: m['chunks'][2].update(crc32=0),
            lambda m: m['code_extents'][1].update(crc32=0),
            lambda m: m['metadata'].__setitem__(0, s.EXT_BASE),
            lambda m: m['payload'].__setitem__(1, s.RAM_END + 4),
            lambda m: m['payload'].__setitem__(0, m['metadata'][0]),
            lambda m: m['zero_ranges'].append([s.EXT_BASE, s.EXT_BASE + 4]),
            lambda m: m['old_zero'].__setitem__(1, s.EXT_BASE + 4),
            lambda m: m.update(production_supported=True),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                m = copy.deepcopy(self.manifest); mutate(m)
                with self.assertRaises(ValueError): s.validate(m, self.image)
        for image in [self.image[:-1], self.image + b'\0', b'X' + self.image[1:]]:
            with self.assertRaises(ValueError): s.validate(self.manifest, image)

    def test_constructor_bounds_and_maximum(self):
        for ext, meta, payload in [(b'',4,4), (b'123',4,4), (bytes(s.EXT_MAX+4),4,4),
                                   (bytes(4),0,4), (bytes(4),4,0), (bytes(4),2,4),
                                   (bytes(4),4,s.NEW_DATA_MAX), (bytes(4),-4,4)]:
            with self.assertRaises(ValueError): s.build(self.core, ext, metadata_bytes=meta, payload_bytes=payload)
        m = s.build(self.core, bytes(s.EXT_MAX), metadata_bytes=4, payload_bytes=s.NEW_DATA_MAX-4)
        self.assertEqual(m['payload'][1], s.EXT_BASE+s.EXT_MAX+s.NEW_DATA_MAX)
        self.assertTrue(s.validate(m, self.core+bytes(s.EXT_MAX)))


if __name__ == '__main__':
    unittest.main()
