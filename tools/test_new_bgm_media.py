# SPDX-License-Identifier: MIT
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import new_bgm_media as b
import new_media as n
from test_new_media import rec


def fixture_root():
    rows=[rec(b'\0',22,2048),rec(b'\1',22,2048)]
    entries={name+';1':row for name,row in b.OLD.items()}
    entries.update({'NEWBOOT.EXE;1':(276270,38912),'NEWCORE.BIN;1':(276289,74400),
                    'SE_VAB.BIN;1':(5316,2112528),'SYSTEM.CNF;1':(23,61)})
    rows.extend(rec(name,*row)for name,row in sorted(entries.items()))
    return b''.join(rows).ljust(2048,b'\0')


class BgmMediaTests(unittest.TestCase):
    def test_only_three_root_extent_fields(self):
        old=fixture_root();new=b.rewrite_root(old)
        before={r['id']:raw for raw,r in n.records(old)}
        after={r['id']:raw for raw,r in n.records(new)}
        self.assertEqual(set(before),set(after))
        for ident,raw in before.items():
            name=ident.decode().removesuffix(';1')
            if name in b.LAYOUT:
                r=n.record(after[ident]);self.assertEqual((r['lba'],r['size']),b.LAYOUT[name])
                self.assertEqual(raw[:2],after[ident][:2]);self.assertEqual(raw[18:],after[ident][18:])
            else:self.assertEqual(raw,after[ident])
        self.assertEqual(len(new),2048)
        with self.assertRaises(ValueError):b.rewrite_root(new)

    def test_missing_duplicate_wrong_owner_or_endian_refused(self):
        raw=fixture_root();rows=n.records(raw)
        missing=b''.join(x for x,r in rows if r['id']!=b'SE_SEQ.BIN;1').ljust(2048,b'\0')
        with self.assertRaises(ValueError):b.rewrite_root(missing)
        duplicate=(b''.join(x for x,r in rows)+next(x for x,r in rows if r['id']==b'SE_SEQ.BIN;1')).ljust(2048,b'\0')
        with self.assertRaises(ValueError):b.rewrite_root(duplicate)
        changed=bytearray(raw);pos=0
        while changed[pos+33:pos+33+changed[pos+32]]!=b'BGM_SEQ.BIN;1':pos+=changed[pos]
        changed[pos+6]^=1
        with self.assertRaises(ValueError):b.rewrite_root(changed)

    def test_owner_and_tail_geometry(self):
        entries={name:dict(lba=l,size=s,directory=False)for name,(l,s)in b.OLD.items()}
        entries['SE_VAB.BIN']=dict(lba=5316,size=2112528,directory=False)
        core={'NEWBOOT.EXE':(276270,38912),'NEWCORE.BIN':(276289,74400)}
        b.validate_owners(entries,core)
        self.assertEqual(b.extent(b.LAYOUT['BGM_SEQ.BIN']),(1046,1404))
        self.assertEqual(b.extent(b.LAYOUT['BGM_VAB.BIN']),(1404,5315))
        self.assertEqual(b.extent(b.LAYOUT['SE_SEQ.BIN']),(276407,276419))
        for lba in [1045,5315,5316,276406,276419]:self.assertFalse(b.in_music_union(lba))
        for lba in [1046,1404,5314,276407,276418]:self.assertTrue(b.in_music_union(lba))
        with self.assertRaises(ValueError):b.validate_owners(entries,{'NEWCORE.BIN':(276407,2048)})
        entries['foreign']=dict(lba=5314,size=2048,directory=False)
        with self.assertRaises(ValueError):b.validate_owners(entries,core)

    def test_profile_and_exact_music_required_before_disc(self):
        with self.assertRaisesRegex(ValueError,'typed'):
            b.prepare('missing','missing','missing','missing','missing',{},seq_archive='missing',bank_archive='missing',expected_bgm_hashes={})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad';p.write_bytes(b'invalid')
            with self.assertRaisesRegex(ValueError,'SHA'):
                b.prepare('missing','missing','missing','missing','missing',{},seq_archive=p,bank_archive=p,expected_bgm_hashes=b.OUTPUT_SHA,target_profile={})

    def test_plan_hash_covers_layout_and_every_pair(self):
        self.assertNotEqual(n.plan_hash({'layout':b.LAYOUT}),n.plan_hash({'layout':b.OLD}))
        self.assertNotEqual(n.plan_hash({'changed_sectors':[{'lba':1046,'after_sha256':'a'}]}),n.plan_hash({'changed_sectors':[{'lba':1046,'after_sha256':'b'}]}))


if __name__=='__main__':unittest.main()
