import hashlib
import os
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path
import new_media as m


def rec(name,lba=23,size=8,suffix=b'XA_SYNTHETIC!!'):
    ident=name if isinstance(name,bytes) else name.encode()
    n=33+len(ident)+(len(ident)%2==0)+len(suffix)
    b=bytearray(n);b[0]=n;b[2:10]=m.bi(lba);b[10:18]=m.bi(size)
    b[28:32]=b'\1\0\0\1';b[32]=len(ident);b[33:33+len(ident)]=ident
    b[33+len(ident)+(len(ident)%2==0):]=suffix
    return bytes(b)


def root():
    return b''.join([rec(b'\0'),rec(b'\1'),rec('ORIGINAL.BIN;1'),rec('SYSTEM.CNF;1')]).ljust(2048,b'\0')


class MediaTests(unittest.TestCase):
    def test_root_preserves_old_and_xa_suffix(self):
        before=root();after,used=m.root_edit(before,{'NEWBOOT.EXE':(100,38912),'NEWCORE.BIN':(119,65536)},40)
        old={r['id']:b for b,r in m.records(before)};new={r['id']:b for b,r in m.records(after)}
        self.assertEqual(new[b'ORIGINAL.BIN;1'],old[b'ORIGINAL.BIN;1'])
        self.assertEqual(new[b'\0'],old[b'\0'])
        self.assertTrue(new[b'NEWBOOT.EXE;1'].endswith(b'XA_SYNTHETIC!!'))
        self.assertEqual(m.record(new[b'NEWCORE.BIN;1'])['lba'],119)
        self.assertEqual(m.record(new[b'SYSTEM.CNF;1'])['size'],40)
        self.assertEqual(used,sum(len(b) for b,r in m.records(after)))

    def test_unknown_new_owner_or_duplicate_refused(self):
        with self.assertRaises(ValueError):m.root_edit(root(),{'OTHER.EXE':(100,1)},40)
        existing,_=m.root_edit(root(),{'NEWBOOT.EXE':(100,38912)},40)
        with self.assertRaises(ValueError):m.root_edit(existing,{'NEWBOOT.EXE':(119,1)},40)

    def test_dual_endian_and_padding_corruption_refused(self):
        b=bytearray(rec('X;1'));b[6]^=1
        with self.assertRaises(ValueError):m.record(b)
        b=bytearray(root());b[-1]=1
        with self.assertRaises(ValueError):m.records(b)

    def test_free_zero_parity_only(self):
        b=bytearray(2352);b[:12]=m.xa.SYNC;b[12:15]=m.xa.address(100);b[15]=2
        b=m.xa.regenerated(b);m.free_sector(b,100)
        bad=bytearray(b);bad[24]=1
        with self.assertRaises(ValueError):m.free_sector(m.xa.regenerated(bad),100)
        bad=bytearray(b);bad[-1]^=1
        with self.assertRaises(ValueError):m.free_sector(bad,100)

    def test_streaming_whitelist_and_inverse(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b'
            original=b'A'*2352+b'B'*2352+b'C'*2352;a.write_bytes(original)
            pairs={1:(b'B'*2352,b'Z'*2352)}
            with a.open('rb') as f:result=m.write_track(f,b,pairs,3,m.sha(original))
            self.assertEqual(result,m.sha(b.read_bytes()))
            self.assertEqual(b.read_bytes(),b'A'*2352+b'Z'*2352+b'C'*2352)
            with a.open('rb') as f,self.assertRaises(FileExistsError):m.write_track(f,b,pairs,3,m.sha(original))
            self.assertEqual(a.read_bytes(),original)

    def test_wrong_preimage_and_source_hash_refused(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'a';a.write_bytes(b'A'*2352)
            with a.open('rb') as f,self.assertRaisesRegex(ValueError,'preimage'):
                m.write_track(f,Path(d)/'b',{0:(b'B'*2352,b'C'*2352)},1,m.sha(a.read_bytes()))
            with a.open('rb') as f,self.assertRaisesRegex(ValueError,'inverse'):
                m.write_track(f,Path(d)/'c',{},1,'0'*64)

    def test_plan_hash_canonical_and_sensitive(self):
        self.assertEqual(m.plan_hash({'a':1,'b':2}),m.plan_hash({'b':2,'a':1}))
        self.assertNotEqual(m.plan_hash({'a':1}),m.plan_hash({'a':2}))

    def test_unknown_artifact_rejected_before_media_access(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'w';p.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError,'SHA'):
                m.prepare('absent','absent',p,p,p,{n:'0'*64 for n in m.NAMES})

    def test_root_capacity_refused(self):
        rows=[rec(b'\0'),rec(b'\1')]+[rec(f'F{i:03}.BIN;1') for i in range(31)]+[rec('SYSTEM.CNF;1')]
        data=b''.join(rows)
        self.assertLess(len(data),2048)
        with self.assertRaisesRegex(ValueError,'capacity'):
            m.root_edit(data.ljust(2048,b'\0'),{'NEWBOOT.EXE':(100,38912),'NEWCORE.BIN':(119,65536)},40)

    def test_plan_hash_and_existing_output_guard(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'private'
            report={'synthetic':'guard only'}
            with patch.object(m,'prepare',return_value=(report,{})):
                with self.assertRaisesRegex(ValueError,'plan SHA'):
                    m.write(None,None,None,None,None,{},'bad',out)
                self.assertFalse(out.exists())
                out.mkdir()
                with self.assertRaisesRegex(ValueError,'fresh private'):
                    m.write(None,None,None,None,None,{},m.plan_hash(report),out)

    def test_fifo_input_refused_without_blocking(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fifo';os.mkfifo(p)
            with self.assertRaisesRegex(ValueError,'regular'):
                m.regular(p)

    def test_symlink_input_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a';p.write_bytes(b'x');q=Path(d)/'q';q.symlink_to(p)
            with self.assertRaises(ValueError):m.regular(q)


if __name__=='__main__':unittest.main()
