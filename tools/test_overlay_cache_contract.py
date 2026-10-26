import unittest
from dataclasses import replace

from overlay_cache_contract import Cache, Context, Entry, Layout, native_tail, restore_hit


class CacheContractTests(unittest.TestCase):
    def setUp(self):
        self.cache = Cache()
        self.context = Context('synthetic-disc', 'synthetic-file-table', 0x20, 1)
        self.a = Layout(1, 8, 5, 8, 12, 8, 0x200, 0x100)
        self.b = replace(self.a, overlay_id=2, file_id=9, decoded_length=8)
        self.packed = b'abcdeXYZ'  # Nonzero sector padding must survive.
        self.pristine = bytes(range(12))

    def fill(self, layout=None):
        layout = layout or self.a
        token = self.cache.begin_fill(self.context, layout)
        self.assertTrue(self.cache.finish_fill(token, self.packed,
                        self.pristine[:layout.decoded_length],
                        io_complete=True, decode_complete=True))

    def test_cold_miss_and_cross_id_hits(self):
        self.assertEqual(self.cache.lookup(self.context, self.a, 0)[0], 'fallback')
        self.fill()
        self.fill(self.b)
        for layout, current in ((self.b, 1), (self.a, 2)):
            self.assertEqual(self.cache.lookup(self.context, layout, current)[0], 'hit')

    def test_pristine_restore_padding_metadata_tail(self):
        self.fill()
        _, entry = self.cache.lookup(self.context, self.a, 2)
        memory = {n: 0xEE for n in range(0x100, 0x220)}
        metadata = []
        restore_hit(memory, metadata, self.a, entry)
        current, result = native_tail(memory, self.a)
        self.assertEqual(bytes(memory[0x200 + i] for i in range(8)), self.packed)
        self.assertEqual(bytes(memory[0x100 + i] for i in range(12)), self.pristine)
        self.assertEqual(metadata, [0x100, 0x200, 0x10C, 0x205, 12])
        self.assertEqual((current, result), (1, 0x6001))
        self.assertEqual([memory[n] for n in range(0x10C, 0x114)], [0] * 8)
        self.assertEqual(memory[0x114], 0xEE)

    def test_same_id_preserves_live_changes_but_resets_bss_each_time(self):
        self.fill()
        memory = {n: 99 for n in range(0x100, 0x114)}
        for _ in range(2):
            self.assertEqual(self.cache.lookup(self.context, self.a, 1), ('same', None))
            native_tail(memory, self.a)
            self.assertEqual(memory[0x100], 99)
            self.assertEqual(memory[0x10C], 0)
            memory[0x10C] = 77

    def test_incomplete_failed_or_wrong_length_fill_never_publishes(self):
        for io, decode, packed, decoded in ((False, True, self.packed, self.pristine),
                (True, False, self.packed, self.pristine),
                (True, True, self.packed[:-1], self.pristine),
                (True, True, self.packed, self.pristine[:-1])):
            token = self.cache.begin_fill(self.context, self.a)
            self.assertFalse(self.cache.finish_fill(token, packed, decoded,
                             io_complete=io, decode_complete=decode))
            self.assertFalse(self.cache.entries)

    def test_failed_refill_drops_prior_valid_entry(self):
        self.fill()
        token = self.cache.begin_fill(self.context, self.a)
        self.assertFalse(self.cache.finish_fill(token, self.packed, self.pristine,
                         io_complete=False, decode_complete=True))
        self.assertEqual(self.cache.lookup(self.context, self.a, 2)[0], 'fallback')

    def test_interruption_stale_token_and_reentrant_fill(self):
        token = self.cache.begin_fill(self.context, self.a)
        self.assertIsNone(self.cache.begin_fill(self.context, self.b))
        self.assertFalse(self.cache.finish_fill(token, self.packed, self.pristine,
                         io_complete=True, decode_complete=True))
        token = self.cache.begin_fill(self.context, self.a)
        self.cache.invalidate()
        self.assertFalse(self.cache.finish_fill(token, self.packed, self.pristine,
                         io_complete=True, decode_complete=True))

    def test_context_layout_mismatches_fallback(self):
        self.fill()
        for context in (replace(self.context, disc='other'),
                        replace(self.context, mapping='changed'),
                        replace(self.context, mode=0), replace(self.context, generation=2)):
            self.assertEqual(self.cache.lookup(context, self.a, 2)[0], 'fallback')
        for layout in (replace(self.a, file_id=10), replace(self.a, destination=0x120),
                       replace(self.a, sector_length=16)):
            self.assertEqual(self.cache.lookup(self.context, layout, 2)[0], 'fallback')

    def test_busy_and_ram_loss_invalidate(self):
        for kwargs in ({'busy': True}, {'ram_ready': False}):
            self.fill()
            self.assertEqual(self.cache.lookup(self.context, self.a, 2, **kwargs)[0], 'fallback')
            self.assertFalse(self.cache.entries)

    def test_partial_fill_lookup_invalidates(self):
        token = self.cache.begin_fill(self.context, self.a)
        self.assertEqual(self.cache.lookup(self.context, self.a, 2)[0], 'fallback')
        self.assertFalse(self.cache.finish_fill(token, self.packed, self.pristine,
                         io_complete=True, decode_complete=True))

    def test_corruption_rejected(self):
        self.fill()
        key = (self.context, self.a)
        good = self.cache.entries[key]
        self.cache.entries[key] = Entry(b'X' + good.packed[1:], good.decoded, good.digest)
        self.assertEqual(self.cache.lookup(self.context, self.a, 2), ('fallback', None))
        self.assertNotIn(key, self.cache.entries)

    def test_fill_copies_mutable_inputs(self):
        packed, decoded = bytearray(self.packed), bytearray(self.pristine)
        token = self.cache.begin_fill(self.context, self.a)
        self.assertTrue(self.cache.finish_fill(token, packed, decoded,
                        io_complete=True, decode_complete=True))
        packed[0] = decoded[0] = 255
        _, entry = self.cache.lookup(self.context, self.a, 2)
        self.assertEqual((entry.packed, entry.decoded), (self.packed, self.pristine))


if __name__ == '__main__':
    unittest.main()
