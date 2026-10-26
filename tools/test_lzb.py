import tempfile
import unittest
from unittest.mock import patch
import contextlib
import io
from pathlib import Path

from lzb import LzbError, decode, main, private_destination


class Stream:
    """Test-only token writer, not a game-data compressor."""
    def __init__(self):
        self.data = bytearray()
        self.bits_left = 0
        self.control_index = 0

    def bits(self, *values):
        for value in values:
            if not self.bits_left:
                self.control_index = len(self.data)
                self.data.append(0)
                self.bits_left = 8
            self.bits_left -= 1
            self.data[self.control_index] |= value << self.bits_left
        return self

    def literal(self, value):
        self.bits(1)
        self.data.append(value)
        return self

    def short(self, distance, length):
        self.bits(0, 0, (length - 2) >> 1, (length - 2) & 1)
        self.data.append(256 - distance)
        return self

    def long(self, distance, length, extended=False):
        self.bits(0, 1)
        packed = ((8192 - distance) << 3) | (0 if extended else length - 2)
        self.data.extend(packed.to_bytes(2, "big"))
        if extended:
            self.data.append(length - 1)
        return self

    def finish(self):
        self.bits(0, 1)
        self.data.extend(b"\0\0\0")
        return bytes(self.data)


class DecodeTests(unittest.TestCase):
    def test_empty(self):
        result = decode(Stream().finish(), max_output=0)
        self.assertEqual(result.data, b"")

    def test_control_refill_and_literals(self):
        stream = Stream()
        expected = bytes(range(35))
        for value in expected:
            stream.literal(value)
        data = stream.finish()
        result = decode(data)
        self.assertEqual(result.data, expected)
        self.assertEqual(result.consumed, len(data))
        self.assertEqual(result.literals, 35)

    def test_short_overlap_all_lengths(self):
        stream = Stream().literal(65)
        for length in range(2, 6):
            stream.short(1, length)
        result = decode(stream.finish())
        self.assertEqual(result.data, b"A" * 15)
        self.assertEqual(result.short_references, 4)

    def test_long_overlap_lengths_and_extended(self):
        stream = Stream().literal(65).literal(66)
        for length in range(3, 10):
            stream.long(2, length)
        stream.long(1, 2, extended=True).long(1, 256, extended=True)
        result = decode(stream.finish())
        self.assertEqual(len(result.data), 302)
        self.assertEqual(result.long_references, 9)

    def test_maximum_distances(self):
        stream = Stream()
        expected = bytearray()
        for n in range(8192):
            value = n % 251
            stream.literal(value)
            expected.append(value)
        stream.long(8192, 3).short(256, 5)
        expected.extend(expected[:3])
        for _ in range(5):
            expected.append(expected[-256])
        self.assertEqual(decode(stream.finish()).data, bytes(expected))

    def test_output_limit_literal_and_reference(self):
        exact = Stream().literal(1).short(1, 5).finish()
        self.assertEqual(decode(exact, max_output=6).data, b"\1" * 6)
        with self.assertRaises(LzbError):
            decode(Stream().literal(1).finish(), max_output=0)
        with self.assertRaises(LzbError):
            decode(exact, max_output=5)
        with self.assertRaises(ValueError):
            decode(b"", max_output=-1)

    def test_reference_before_start(self):
        for stream in (Stream().short(1, 2), Stream().long(1, 3)):
            with self.assertRaises(LzbError):
                decode(stream.finish())

    def test_every_truncation_fails(self):
        data = Stream().literal(65).short(1, 4).long(1, 32, extended=True).finish()
        for end in range(len(data)):
            with self.subTest(end=end), self.assertRaises(LzbError):
                decode(data[:end])

    def test_trailing_default_rejected(self):
        data = Stream().literal(65).finish()
        with self.assertRaises(LzbError):
            decode(data + b"extra")
        self.assertEqual(decode(data + b"extra", allow_trailing=True).consumed, len(data))

    def test_private_destination_resolves_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "private").mkdir()
            self.assertEqual(private_destination(root / "private/out"), root / "private/out")
            with self.assertRaises(ValueError):
                private_destination(root / "private/../out")
            (root / "private/escape").symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                private_destination(root / "private/escape/out")

    def test_cli_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "private"
            root.mkdir()
            source, destination = root / "source.lzb", root / "decoded"
            source.write_bytes(Stream().literal(65).finish())
            args = ["lzb.py", str(source), str(destination)]
            with patch("sys.argv", args), contextlib.redirect_stdout(io.StringIO()):
                main()
            self.assertEqual(destination.read_bytes(), b"A")
            destination.write_bytes(b"preserve")
            with patch("sys.argv", args), self.assertRaises(FileExistsError):
                main()
            self.assertEqual(destination.read_bytes(), b"preserve")

    def test_cli_invalid_stream_creates_no_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "private"
            root.mkdir()
            source, destination = root / "source.lzb", root / "decoded"
            source.write_bytes(b"broken")
            with patch("sys.argv", ["lzb.py", str(source), str(destination)]):
                with self.assertRaises(LzbError):
                    main()
            self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
