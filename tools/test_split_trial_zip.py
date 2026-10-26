# SPDX-License-Identifier: MIT
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from split_trial_zip import (split,digest,JoinedParts,PartWriter,FORMAT,PART_LIMIT)

HELPER=Path(__file__).resolve().parent.parent/'private/colab-split-helper/split_join.py'


class SplitTests(unittest.TestCase):
    def fixture(self,root,name='SRW_NEW_TRIAL.chd'):
        p=Path(root)/'private';p.mkdir()
        source=p/name
        source.write_bytes(b'MComprHD'+bytes(range(256))*1024+bytes(73))
        return p,source

    def test_stream_four_parts_and_virtual_crc_readback(self):
        for name in ['SRW_NEW_TRIAL.chd','試験.chd']:
            with self.subTest(name=name),tempfile.TemporaryDirectory()as tmp:
                private,source=self.fixture(tmp,name);h=digest(source)
                manifest=split(source,private/'parts',expected_size=h['bytes'],expected_sha256=h['sha256'],expected_md5=h['md5'])
                m=json.loads(manifest.read_text())
                self.assertEqual(m['format'],FORMAT)
                self.assertEqual(m['source'],{'name':source.name,**h})
                self.assertEqual(len(m['parts']),4)
                self.assertEqual(len(list(manifest.parent.iterdir())),5)
                self.assertFalse(any(p.suffix=='.zip'for p in private.rglob('*')))
                self.assertTrue(all(0<r['bytes']<PART_LIMIT for r in m['parts']))
                self.assertEqual(sum(r['bytes']for r in m['parts']),m['archive']['bytes'])
                paths=[manifest.parent/r['name']for r in m['parts']]
                for path,record in zip(paths,m['parts']):
                    self.assertEqual(record['name'],path.name)
                    self.assertEqual(record['sha256'],digest(path)['sha256'])
                with JoinedParts(paths)as stream:
                    stream.seek(-22,io.SEEK_END);self.assertEqual(stream.read(4),b'PK\x05\x06')
                    stream.seek(0)
                    with zipfile.ZipFile(stream)as zf:
                        self.assertEqual(zf.namelist(),[name])
                        self.assertEqual(zf.read(name),source.read_bytes())
                        self.assertIsNone(zf.testzip())
                self.assertEqual(digest(source),h)
                # Deterministic ZIP and parts despite destination path changes.
                second=split(source,private/'second',expected_size=h['bytes'])
                m2=json.loads(second.read_text())
                self.assertEqual(m['archive'],m2['archive'])
                self.assertEqual(m['parts'],m2['parts'])

    @unittest.skipUnless(HELPER.is_file(),'private existing Colab helper unavailable')
    def test_existing_colab_join_compatibility(self):
        spec=importlib.util.spec_from_file_location('existing_split_join',HELPER)
        helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
        with tempfile.TemporaryDirectory()as tmp:
            private,source=self.fixture(tmp);h=digest(source)
            manifest=split(source,private/'parts',expected_size=h['bytes'])
            destination=private/'joined';destination.mkdir()
            result=helper.join_parts(manifest,destination,private/'scratch')
            self.assertEqual(result.read_bytes(),source.read_bytes())
            self.assertEqual(helper.digest(result),h)

    def test_bad_source_hash_size_and_limit_leave_no_output(self):
        with tempfile.TemporaryDirectory()as tmp:
            private,source=self.fixture(tmp);h=digest(source)
            output=private/'out'
            for kwargs in [dict(expected_size=h['bytes']+1),
                           dict(expected_size=h['bytes'],expected_sha256='0'*64),
                           dict(expected_size=h['bytes'],expected_md5='0'*32)]:
                with self.assertRaises(ValueError):split(source,output,**kwargs)
                self.assertFalse(output.exists())
            with patch('split_trial_zip.PART_LIMIT',10),self.assertRaises(ValueError):
                split(source,output,expected_size=h['bytes'])
            self.assertFalse(output.exists())
            self.assertEqual(digest(source),h)

    def test_no_overwrite_symlink_or_public_output(self):
        with tempfile.TemporaryDirectory()as tmp:
            private,source=self.fixture(tmp);h=digest(source)
            existing=private/'existing';existing.mkdir();marker=existing/'keep';marker.write_text('keep')
            for output in [existing,Path(tmp)/'public']:
                with self.assertRaises(ValueError):split(source,output,expected_size=h['bytes'])
            link=private/'link.chd';link.symlink_to(source)
            with self.assertRaises(ValueError):split(link,private/'linkout',expected_size=h['bytes'])
            self.assertEqual(list(existing.iterdir()),[marker])
            self.assertEqual(marker.read_text(),'keep')
            self.assertEqual(digest(source),h)

    def test_source_change_detected_before_output(self):
        with tempfile.TemporaryDirectory()as tmp:
            private,source=self.fixture(tmp);h=digest(source)
            def changed(path):
                actual=digest(path)
                source.write_bytes(source.read_bytes()+b'changed')
                return actual
            with patch('split_trial_zip.digest',side_effect=changed),self.assertRaisesRegex(ValueError,'stat changed'):
                split(source,private/'out',expected_size=h['bytes'])
            self.assertFalse((private/'out').exists())

    def test_nonseekable_writer_and_virtual_boundaries(self):
        with tempfile.TemporaryDirectory()as tmp:
            out=Path(tmp);writer=PartWriter(out,'sample.zip',17)
            self.assertFalse(writer.seekable())
            with self.assertRaises(io.UnsupportedOperation):writer.seek(0)
            writer.write(b'abcdefgh');writer.write(b'ijklmnopq');writer.finish();writer.close()
            with JoinedParts(writer.parts)as stream:
                self.assertEqual(stream.read(6),b'abcdef')
                stream.seek(-2,io.SEEK_CUR);self.assertEqual(stream.read(10),b'efghijklmn')
                stream.seek(99);self.assertEqual(stream.read(),b'')
                with self.assertRaises(ValueError):stream.seek(-1)

if __name__=='__main__':unittest.main()
