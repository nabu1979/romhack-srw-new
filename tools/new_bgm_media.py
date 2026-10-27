# SPDX-License-Identifier: MIT
"""Exact two-song media PLAN only. No writer or game bytes embedded.

Extends the reviewed named-wrapper plan. Moves unchanged SE_SEQ only; aliases
only exact SEQ10/45 bytes. All track geometry and all other ISO owners remain.
"""
from pathlib import Path
import new_media as n
import bgm_replacement as bgm

LAYOUT = {'BGM_SEQ.BIN': (1046, 731523), 'BGM_VAB.BIN': (1404, 8008768),
          'SE_SEQ.BIN': (276407, 22639)}
OLD = {'BGM_SEQ.BIN': (1046, 767507), 'BGM_VAB.BIN': (1421, 7950576),
       'SE_SEQ.BIN': (5304, 22639)}
SE_SHA = '8cfd753bd1c0327207b179de85f20376b0d4bf364f909508e45f857ab79029d3'
OUTPUT_SHA = {'BGM_SEQ.BIN': '912efb57257aab4485c831d80e7552144af8f75278bd8c5d387aecb9cca4c6a0',
              'BGM_VAB.BIN': 'ad64b107cb8086f137a77eb8680cd08eab8c703237062443e592e147f38b62de'}
TABLE_SHA = {0x800863ec: '939a450f9746af36f0ec7a93c37a331d17b53a077a833b10b5b70b22152fa05b',
             0x80086568: '7aa8de25b662b80f742aa01fa22066bb97dee49606163fff7e1c2aab4a3a7f6b'}
need = n.need


def extent(row):
    lba, size = row
    return lba, lba + (size + 2047) // 2048


def in_music_union(lba):
    return 1046 <= lba < 5315 or 276407 <= lba < 276419


def rewrite_root(data):
    """Only three existing records' dual-endian extent/size; preserve padding."""
    n.records(data)  # validates padding and all record shapes
    out = bytearray(data); seen = set(); pos = 0
    while pos < len(data):
        size = data[pos]
        if not size:
            pos = (pos // 2048 + 1) * 2048; continue
        record = n.record(data[pos:pos+size])
        name = record['id'].decode('ascii').removesuffix(';1')
        if name in LAYOUT:
            need(name not in seen and not record['directory'], 'unique regular music owner')
            need((record['lba'], record['size']) == OLD[name], 'original music root preimage')
            lba, length = LAYOUT[name]
            out[pos+2:pos+10] = n.bi(lba); out[pos+10:pos+18] = n.bi(length)
            seen.add(name)
        pos += size
    need(seen == set(LAYOUT), 'all three music root owners')
    before, after = n.records(data), n.records(out)
    need(len(before) == len(after), 'root record count preserved')
    for (old, a), (new, b) in zip(before, after):
        name = a['id'].decode('ascii').removesuffix(';1')
        need(a['id'] == b['id'], 'root names/order preserved')
        need(old[:2] == new[:2] and old[18:] == new[18:] if name in LAYOUT else old == new,
             'only selected extent/size fields')
    return bytes(out)


def validate_owners(entries, base_extents):
    for name, wanted in OLD.items():
        r = entries[name]
        need((r['lba'], r['size']) == wanted and not r['directory'], 'exact old music owner')
    for name, row in LAYOUT.items():
        lo, hi = extent(row)
        need(0 <= lo < hi <= n.FREE_END, 'bounded new music extent')
        for other, r in entries.items():
            if other in LAYOUT: continue
            a, z = extent((r['lba'], r['size']))
            need(hi <= a or z <= lo, 'unrelated ISO owner overlap')
        for a, size in base_extents.values():
            z = a + (size+2047)//2048
            need(hi <= a or z <= lo, 'wrapper/core overlap')
    ranges = sorted(extent(x) for x in LAYOUT.values())
    need(all(z <= a for (_, z), (a, _) in zip(ranges, ranges[1:])), 'music extents overlap')


def prepare(track1, track2, wrapper, core, target, expected_artifact_hashes, *,
            seq_archive, bank_archive, expected_bgm_hashes,
            scatter_manifest=None, target_profile=None, boot_filename="NEWBOOT.EXE"):
    need(target_profile is not None, 'typed two-table target profile required')
    blobs = {}
    for name, path in [('BGM_SEQ.BIN', seq_archive), ('BGM_VAB.BIN', bank_archive)]:
        with n.regular(path) as f:
            before = n.fingerprint(f); data = f.read()
            need(before == n.fingerprint(f), 'music input changed')
        need(expected_bgm_hashes.get(name) == OUTPUT_SHA[name] == n.sha(data), 'exact reviewed music SHA')
        need(len(data) == LAYOUT[name][1], 'exact music size')
        blobs[name] = data
    with n.regular(target) as f:
        before = n.fingerprint(f); target_bytes = f.read()
        need(before == n.fingerprint(f), 'target stability')
    for address, digest in TABLE_SHA.items():
        offset = bgm.boot_offset(address)
        need(n.sha(target_bytes[offset:offset+47*8]) == digest, 'exact rebuilt tuple table')
    # Revalidate every request against its archive and explicit only-10/45 alias.
    seq_rows = bgm.table(target_bytes, bgm.TABLES['seq'])
    seq_parts = bgm.extract_bounded(blobs['BGM_SEQ.BIN'], seq_rows)
    packed, expected_rows = bgm.compact_selected_equal_seq(seq_parts)
    need(packed == blobs['BGM_SEQ.BIN'] and seq_rows == expected_rows, 'compact archive/table consistency')
    bgm.split_contiguous(blobs['BGM_VAB.BIN'], bgm.table(target_bytes, bgm.TABLES['bank']))
    with n.regular(track1) as source, n.regular(track2) as audio:
        input_fingerprints = (n.fingerprint(source), n.fingerprint(audio))
    base, base_pairs = n.prepare(track1, track2, wrapper, core, target, expected_artifact_hashes,
                                scatter_manifest=scatter_manifest, target_profile=target_profile, boot_filename=boot_filename)
    need(base['artifacts']['SLPS_005.50']['sha256'] == n.sha(target_bytes), 'same target across plans')
    pairs = dict(base_pairs)
    with n.regular(track1) as f:
        before = n.fingerprint(f)
        need(before == input_fingerprints[0], 'same original across base and music plans')
        entries = n.inventory(f)
        validate_owners(entries, base['new_extents'])
        cache = {}
        def old_sector(lba):
            if lba not in cache:
                raw = n.sector(f, lba)
                if 276407 <= lba < 276419: n.free_sector(raw,lba)
                else: n.xa.validate_sector(raw,lba)
                cache[lba] = raw
            return cache[lba]
        def original_file(name):
            start, size = OLD[name]
            return b''.join(old_sector(l)[24:2072] for l in range(start,start+(size+2047)//2048))[:size]
        old_hashes = {}
        for name, digest in [('BGM_SEQ.BIN',bgm.EXPECTED['seq']),
                             ('BGM_VAB.BIN',bgm.EXPECTED['bank']),('SE_SEQ.BIN',SE_SHA)]:
            original = original_file(name)
            need(n.sha(original) == digest, 'exact original music/SE content')
            old_hashes[name] = digest
            if name == 'SE_SEQ.BIN': blobs[name] = original
        need(22 in pairs and pairs[22][0] == old_sector(22), 'reviewed wrapper root pair')
        merged_root = rewrite_root(n.xa.validate_sector(pairs[22][1],22))
        root_sector = bytearray(pairs[22][1]); root_sector[24:2072] = merged_root
        pairs[22] = (pairs[22][0], n.xa.regenerated(root_sector))
        need(n.xa.validate_sector(pairs[22][1],22) == merged_root, 'merged root parity')
        for name, blob in blobs.items():
            lo, hi = extent(LAYOUT[name])
            for index, lba in enumerate(range(lo,hi)):
                need(in_music_union(lba) and lba not in base_pairs, 'new music sector whitelist')
                old = old_sector(lba)
                if lba >= 276407: n.free_sector(old,lba)
                new = bytearray(old)
                new[16:24] = bytes((0,0,0x89 if lba == hi-1 else 8,0))*2
                new[24:2072] = blob[index*2048:(index+1)*2048].ljust(2048,b'\0')
                new = n.xa.regenerated(new)
                need(n.xa.validate_sector(new,lba) == new[24:2072], 'new music parity')
                if new != old: pairs[lba] = (old,new)
        # SE bytes relocated, untouched SE_VAB and every unrelated owner proven by sector disjointness.
        changed_extra = set(pairs)-set(base_pairs)
        need(all(in_music_union(l) for l in changed_extra), 'no extra writes')
        need(5315 not in pairs and 5316 not in pairs and n.SECTORS-1 not in pairs, 'boundary and final sector preservation')
        for name,r in entries.items():
            if name in LAYOUT or name in ('SLPS_005.50','SYSTEM.CNF'): continue
            lo,hi=extent((r['lba'],r['size']))
            need(not any(lo <= l < hi for l in changed_extra), 'other file sector preservation')
        virtual_hashes = {}
        for name, blob in blobs.items():
            lo, hi = extent(LAYOUT[name])
            restored = b''.join((pairs[l][1] if l in pairs else old_sector(l))[24:2072]
                                for l in range(lo,hi))[:len(blob)]
            need(restored == blob, 'virtual ISO file content readback')
            virtual_hashes[name] = n.sha(restored)
        need(n.fingerprint(f) == before, 'original track changed during plan')
    with n.regular(track2) as audio:
        need(n.fingerprint(audio) == input_fingerprints[1], 'original audio stability')
    report = dict(schema='srw-new-confirmed-two-bgm-media-plan-v1', base_plan_sha256=n.plan_hash(base),
                  base=base, layout=LAYOUT, old_layout=OLD, original_content_sha256=old_hashes,
                  replacement_content={name:dict(bytes=len(data),sha256=n.sha(data)) for name,data in blobs.items()},
                  virtual_iso_file_sha256=virtual_hashes,
                  seq_alias={'retained_index':10,'alias_index':45,'bytes_saved':15559,'contents_unchanged':True},
                  preserved=dict(other_iso_owner_extents=True,other_iso_owner_sectors=True,se_seq_contents=True,
                                 track1_sector_count=n.SECTORS,track2_sha256=n.TRACK2_SHA,volume_sectors=n.VOLUME,
                                 last_sector_sha256=n.LAST_SHA,path_tables=True),
                  changed_sectors=[dict(lba=l,before_sha256=n.sha(a),after_sha256=n.sha(b)) for l,(a,b) in sorted(pairs.items())],
                  runtime_verified=False,media_written=False)
    return report,pairs
