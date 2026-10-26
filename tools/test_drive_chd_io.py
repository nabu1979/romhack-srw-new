"""Offline safeguards for Drive I/O; no credentials or actual CHD required."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from drive_chd_io import validate_remote_checksums, hashes, verify_chd_file


class DriveChecksumsTests(unittest.TestCase):
    def setUp(self):
        self.payload = b"MComprHD" + (b"example bytes only" * 15)
        self.local = {
            "bytes": len(self.payload),
            "md5": hashlib.md5(self.payload).hexdigest(),
            "sha256": hashlib.sha256(self.payload).hexdigest(),
        }

    def test_both_checksums(self):
        checks = validate_remote_checksums({
            "md5Checksum": self.local["md5"],
            "sha256Checksum": self.local["sha256"],
        }, self.local)
        self.assertEqual(checks, ["sha256", "md5"])

    def test_md5_only(self):
        self.assertEqual(validate_remote_checksums({
            "md5Checksum": self.local["md5"]
        }, self.local), ["md5"])

    def test_sha256_only(self):
        self.assertEqual(validate_remote_checksums({
            "sha256Checksum": self.local["sha256"]
        }, self.local), ["sha256"])

    def test_mismatch_never_passes(self):
        with self.assertRaises(RuntimeError):
            validate_remote_checksums({
                "sha256Checksum": "0" * 64,
                "md5Checksum": self.local["md5"],
            }, self.local)

    def test_missing_server_checksum_fails(self):
        with self.assertRaises(RuntimeError):
            validate_remote_checksums({}, self.local)

    def test_local_hash_and_header(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "synthetic.chd"
            f.write_bytes(self.payload)
            self.assertEqual(hashes(f), self.local)
            verify_chd_file(f)
            f.write_bytes(b"Not a CHD")
            with self.assertRaises(RuntimeError):
                verify_chd_file(f)


if __name__ == "__main__":
    unittest.main()
