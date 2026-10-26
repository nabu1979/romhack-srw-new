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



class DriveMetadataTests(unittest.TestCase):
    """Access and privacy must be positively verified, not inferred from missing fields."""

    def setUp(self):
        from unittest.mock import Mock
        self.service = Mock()

    def metadata(self, value):
        self.service.files.return_value.get.return_value.execute.return_value = value

    def folder(self):
        import drive_chd_io as io
        return {"id": io.TARGET_FOLDER, "mimeType": "application/vnd.google-apps.folder",
                "shared": False, "trashed": False, "capabilities": {"canAddChildren": True}}

    def source(self):
        import drive_chd_io as io
        disc = io.DISCS["main"]
        return {"id": disc.file_id, "name": disc.filename, "size": str(disc.size),
                "mimeType": "application/octet-stream", "parents": [io.SOURCE_FOLDER],
                "shared": False, "trashed": False, "capabilities": {"canDownload": True},
                "md5Checksum": "0" * 32}

    def test_target_write_permission_is_checked_without_writing(self):
        import drive_chd_io as io
        self.metadata(self.folder())
        io.assert_private_folder(self.service, io.TARGET_FOLDER, writable=True)
        self.service.files.return_value.create.assert_not_called()

    def test_folder_unknown_or_unsafe_metadata_fails_closed(self):
        import drive_chd_io as io
        for key, bad in (("shared", None), ("shared", True), ("trashed", None),
                         ("trashed", True), ("id", "other")):
            with self.subTest(key=key, value=bad):
                item = self.folder()
                item[key] = bad
                self.metadata(item)
                with self.assertRaises(RuntimeError):
                    io.assert_private_folder(self.service, io.TARGET_FOLDER)

    def test_target_missing_or_denied_write_permission_fails(self):
        import drive_chd_io as io
        for caps in ({}, {"canAddChildren": False}, {"canAddChildren": None}):
            with self.subTest(caps=caps):
                item = self.folder()
                item["capabilities"] = caps
                self.metadata(item)
                with self.assertRaises(RuntimeError):
                    io.assert_private_folder(self.service, io.TARGET_FOLDER, writable=True)

    def test_source_does_not_need_write_permission(self):
        import drive_chd_io as io
        item = self.folder()
        item["capabilities"] = {}
        self.metadata(item)
        io.assert_private_folder(self.service, io.TARGET_FOLDER)

    def test_valid_source_is_readable(self):
        import drive_chd_io as io
        self.metadata(self.source())
        self.assertEqual(io.checked_disc_meta(self.service, "main"), self.source())

    def test_source_unknown_or_unsafe_metadata_fails_closed(self):
        import drive_chd_io as io
        for key, bad in (("id", "other"), ("shared", None), ("shared", True),
                         ("trashed", None), ("trashed", True), ("parents", []),
                         ("capabilities", {}), ("capabilities", {"canDownload": False}),
                         ("size", "1"), ("md5Checksum", None)):
            with self.subTest(key=key, value=bad):
                item = self.source()
                item[key] = bad
                self.metadata(item)
                with self.assertRaises(RuntimeError):
                    io.checked_disc_meta(self.service, "main")

    def test_fields_request_access_and_trash_state(self):
        import drive_chd_io as io
        self.metadata(self.folder())
        io.meta(self.service, io.TARGET_FOLDER)
        fields = self.service.files.return_value.get.call_args.kwargs["fields"]
        self.assertIn("trashed", fields)
        self.assertIn("canAddChildren", fields)
        self.assertIn("canDownload", fields)


class UploadMetadataTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import Mock, patch
        import sys
        import types
        import drive_chd_io as io
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "synthetic.chd"
        self.path.write_bytes(b"MComprHD" + b"synthetic transfer fixture")
        self.local = io.hashes(self.path)
        self.remote = {"id": "test-output", "name": "test.chd", "size": str(self.local["bytes"]),
                       "parents": [io.TARGET_FOLDER], "mimeType": "application/octet-stream",
                       "shared": False, "trashed": False, "md5Checksum": self.local["md5"],
                       "sha256Checksum": self.local["sha256"]}
        self.service = Mock()
        http = types.ModuleType("googleapiclient.http")
        http.MediaFileUpload = Mock()
        self.media = http.MediaFileUpload
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, {"googleapiclient.http": http}).start()

    def test_existing_private_identical_output_is_reused(self):
        from unittest.mock import patch
        import drive_chd_io as io
        with patch.object(io, "matching_remote_file", return_value=self.remote):
            self.assertEqual(io.upload(self.service, self.path, "test.chd"), self.remote)
        self.service.files.return_value.create.assert_not_called()
        self.media.assert_not_called()

    def test_existing_unverified_privacy_is_not_reused_or_overwritten(self):
        from unittest.mock import patch
        import drive_chd_io as io
        for field in ("shared", "trashed"):
            with self.subTest(field=field):
                remote = {k: v for k, v in self.remote.items() if k != field}
                with patch.object(io, "matching_remote_file", return_value=remote):
                    with self.assertRaises(RuntimeError):
                        io.upload(self.service, self.path, "test.chd")
        self.service.files.return_value.create.assert_not_called()

    def test_new_output_is_checked_by_metadata_without_redownload(self):
        from unittest.mock import patch
        import drive_chd_io as io
        self.service.files.return_value.create.return_value.next_chunk.return_value = (
            None, {"id": self.remote["id"]})
        with patch.object(io, "matching_remote_file", return_value=None), \
                patch.object(io, "meta", return_value=self.remote):
            self.assertEqual(io.upload(self.service, self.path, "test.chd"), self.remote)
        self.service.files.return_value.get_media.assert_not_called()

    def test_new_output_missing_privacy_or_trash_status_fails(self):
        from unittest.mock import patch
        import drive_chd_io as io
        self.service.files.return_value.create.return_value.next_chunk.return_value = (
            None, {"id": self.remote["id"]})
        for field in ("shared", "trashed"):
            with self.subTest(field=field):
                remote = {k: v for k, v in self.remote.items() if k != field}
                with patch.object(io, "matching_remote_file", return_value=None), \
                        patch.object(io, "meta", return_value=remote):
                    with self.assertRaises(RuntimeError):
                        io.upload(self.service, self.path, "test.chd")
        self.service.files.return_value.delete.assert_not_called()
        self.service.files.return_value.update.assert_not_called()


class DownloadNoOverwriteTests(unittest.TestCase):
    def setUp(self):
        import sys
        import types
        from unittest.mock import Mock, patch
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "target.chd"
        self.service = Mock()
        http = types.ModuleType("googleapiclient.http")
        http.MediaIoBaseDownload = Mock()
        self.downloader = http.MediaIoBaseDownload.return_value
        self.modules = patch.dict(sys.modules, {"googleapiclient.http": http})
        self.modules.start()
        self.addCleanup(self.modules.stop)

    def test_exclusive_create_race_never_renames_other_file(self):
        import drive_chd_io as io
        from unittest.mock import patch
        def competing_create(path, mode):
            self.assertEqual(mode, "xb")
            with open(path, "wb") as out:
                out.write(b"another process owns this")
            raise FileExistsError(path)
        with patch.object(Path, "open", competing_create):
            with self.assertRaises(FileExistsError):
                io.download(self.service, "fixture", self.path)
        self.assertEqual(self.path.read_bytes(), b"another process owns this")
        self.assertFalse(self.path.with_suffix(".chd.UNVERIFIED").exists())
        self.service.files.return_value.get_media.assert_not_called()

    def test_own_partial_download_is_quarantined(self):
        import drive_chd_io as io
        self.downloader.next_chunk.side_effect = RuntimeError("fixture transfer interrupted")
        with self.assertRaises(RuntimeError):
            io.download(self.service, "fixture", self.path)
        self.assertFalse(self.path.exists())
        self.assertTrue(self.path.with_suffix(".chd.UNVERIFIED").exists())


if __name__ == "__main__":
    unittest.main()
