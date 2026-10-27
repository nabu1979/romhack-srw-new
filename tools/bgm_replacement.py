# SPDX-License-Identifier: MIT
"""Two explicitly selected native SEQ/VAB replacements; no renderer/media writer.

Pure byte transformations. No audio or proprietary bytes are embedded here.
The caller owns ISO placement, sector parity, private output and native playback
validation. Returning a container is NOT a claim that a playable ISO was built.
"""
import hashlib
import struct

COUNT = 47
LOAD = 0x80030000
TABLES = {'seq': 0x800863EC, 'bank': 0x80086568}
PAIR = 0x800862C8
CONTROL = 0x80086388
REPLACEMENTS = {24: 60, 34: 49}
EXPECTED = {
    'boot': '72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50',
    'seq': 'd232161c453fee0fc94a294d9f22af84da8b2786626f07008609bef190962f5a',
    'bank': '0ec3b34083f5e288cad9539a273b3ca504a76296022cb71f025adc865ca1b7d5',
    'source': 'e4f9f089a7330b68b7e1d63165a5d686b8f959a66746b7942bd7645dc064964c',
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def boot_offset(address):
    return address - LOAD + 2048


def table(boot, address):
    offset = boot_offset(address)
    need(0 <= offset and offset + COUNT * 8 <= len(boot), 'table bounds')
    return [struct.unpack_from('<II', boot, offset + i * 8) for i in range(COUNT)]


def split_contiguous(data, rows):
    cursor = 0
    result = []
    for offset, length in rows:
        need(offset == cursor and 0 < length <= len(data) - offset,
             'exact contiguous nonempty archive coverage')
        result.append(data[offset:offset + length])
        cursor += length
    need(cursor == len(data), 'archive trailing data')
    return result


def extract_bounded(data, rows):
    """Extract explicit table entries, permitting exact immutable range aliases."""
    result = []
    for offset, length in rows:
        need(type(offset) is int and type(length) is int and
             0 <= offset <= len(data) and 0 < length <= len(data) - offset,
             'bounded nonempty archive entry')
        result.append(data[offset:offset + length])
    return result


def compact_selected_equal_seq(parts):
    """Only the source-verified 10/45 duplicate; not generic deduplication."""
    need(len(parts) == COUNT and parts[10] == parts[45] and
         len(parts[10]) == 15559, 'exact SEQ10/45 alias precondition')
    payload, rows = bytearray(), []
    for index, part in enumerate(parts):
        need(isinstance(part, bytes) and part, 'nonempty immutable part')
        if index == 45:
            rows.append(rows[10])
        else:
            rows.append((len(payload), len(part)))
            payload.extend(part)
    need(extract_bounded(payload, rows) == parts, 'alias content preservation')
    return bytes(payload), rows


def repack(parts):
    rows, cursor = [], 0
    for part in parts:
        need(isinstance(part, bytes) and part, 'nonempty immutable part')
        need(cursor + len(part) <= 0xFFFFFFFF, '32-bit archive capacity')
        rows.append((cursor, len(part)))
        cursor += len(part)
    return b''.join(parts), rows


def inspect_bank(data):
    need(len(data) >= 2592 and data[:4] == b'pBAV', 'VAB signature/length')
    version, _, size = struct.unpack_from('<III', data, 4)
    need(version == 7 and size == len(data), 'VAB v7/full size')
    programs, tone_count, samples = struct.unpack_from('<HHH', data, 18)
    need(0 < programs <= 128 and samples <= 255, 'VAB counts')
    header = 32 + 128 * 16 + programs * 512 + 512
    need(header <= len(data), 'VAB header bound')
    sample_sizes = struct.unpack_from('<256H', data, header - 512)
    need(sample_sizes[0] == 0 and header + sum(sample_sizes[1:samples + 1]) * 8 == len(data),
         'VAB exact sample coverage')
    active = [i for i in range(128) if data[32 + i * 16]]
    need(len(active) == programs, 'VAB active program count')
    actual_tones, sample_ids, regions = 0, set(), {}
    for compact, program in enumerate(active):
        tones = data[32 + program * 16]
        need(1 <= tones <= 16, 'VAB tone count bound')
        actual_tones += tones
        regions[program] = []
        for i in range(tones):
            offset = 2080 + compact * 512 + i * 32
            low, high = data[offset + 6:offset + 8]
            parent, sample = struct.unpack_from('<HH', data, offset + 20)
            need(parent == program and low <= high <= 127, 'VAB tone program/key range')
            need(1 <= sample <= samples and sample_sizes[sample] > 0, 'VAB tone sample reference')
            sample_ids.add(sample)
            regions[program].append((low, high, sample))
    need(actual_tones == tone_count, 'VAB tone total')
    return {'version': version, 'bytes': len(data), 'programs': active,
            'tone_count': tone_count, 'sample_count': samples, 'header_bytes': header,
            'sample_bytes': len(data) - header, 'referenced_samples': sorted(sample_ids),
            'regions': regions, 'sample_sha256': sha(data[header:])}


def inspect_sequence(data):
    """Bounded physical event walk, not SDK/loop execution. Preserve all bytes."""
    need(len(data) >= 18 and data[:8] == b'pQES\0\0\0\1', 'SEQ v1 header')
    ppqn = int.from_bytes(data[8:10], 'big')
    tempo = int.from_bytes(data[10:13], 'big')
    need(ppqn > 0 and tempo > 0, 'SEQ tempo/division')
    pos, running, ticks, events = 15, None, 0, 0
    program = [None] * 16
    note_programs, notes, controls, tempo_events = set(), [], [], []

    def take(n):
        nonlocal pos
        need(0 <= n <= len(data) - pos, 'SEQ event bounds')
        value = data[pos:pos + n]
        pos += n
        return value

    def vlq():
        value = 0
        for _ in range(4):
            byte = take(1)[0]
            value = (value << 7) | (byte & 127)
            if not byte & 128:
                return value
        raise ValueError('SEQ excessive VLQ')

    while pos < len(data):
        ticks += vlq()
        first = take(1)[0]
        if first & 128:
            running = first
        else:
            need(running is not None and running < 0xF0, 'SEQ invalid running status')
            pos -= 1
        status = running
        events += 1
        if status == 0xFF:
            subtype = take(1)[0]
            if subtype == 0x2F:
                need(not any(data[pos:]), 'SEQ unexpected nonzero end padding')
                return {'ppqn': ppqn, 'tempo_us': tempo, 'time_signature_raw': list(data[13:15]),
                        'events': events, 'physical_ticks': ticks, 'end_offset': pos,
                        'note_programs': sorted(note_programs), 'notes': notes,
                        'controls': controls, 'tempo_events': tempo_events}
            need(subtype == 0x51, 'unsupported SEQ meta event')
            tempo_events.append((ticks, int.from_bytes(take(3), 'big')))
            continue
        kind, channel = status & 0xF0, status & 15
        need(kind in (0x80, 0x90, 0xA0, 0xB0, 0xC0, 0xD0, 0xE0), 'unsupported SEQ event')
        values = take(1 if kind in (0xC0, 0xD0) else 2)
        need(all(x < 128 for x in values), 'SEQ 7-bit event payload')
        if kind == 0xC0:
            program[channel] = values[0]
        elif kind == 0x90 and values[1]:
            need(program[channel] is not None, 'unproven implicit SEQ instrument')
            note_programs.add(program[channel])
            notes.append((program[channel], values[0]))
        elif kind == 0xB0:
            controls.append((ticks, channel, values[0], values[1]))
    raise ValueError('SEQ missing end event')


def source_pair(archive, index):
    need(len(archive) >= 384 and struct.unpack_from('<I', archive)[0] == 384,
         'source 96-slot directory')
    offsets = [i * 4 + struct.unpack_from('<I', archive, i * 4)[0] for i in range(96)]
    need(offsets[0] == 384 and offsets[-1] == len(archive) and
         all(x <= y for x, y in zip(offsets, offsets[1:])), 'source directory bounds')
    need(0 <= index < 95, 'source record index')
    record = archive[offsets[index]:offsets[index + 1]]
    need(len(record) > 8, 'source placeholder is not music')
    seq_end, header_end = struct.unpack_from('<II', record)
    header_end += 4
    need(8 < seq_end < header_end <= len(record), 'source record subranges')
    seq, bank = record[8:seq_end], record[seq_end:]
    fmt = inspect_bank(bank)
    need(fmt['header_bytes'] == header_end - seq_end, 'source header/sample boundary')
    parsed = inspect_sequence(seq)
    need(set(parsed['note_programs']) <= set(fmt['programs']), 'missing source program')
    for program, key in parsed['notes']:
        need(any(low <= key <= high for low, high, _ in fmt['regions'][program]),
             'source note outside all tone regions')
    return seq, bank, {'bank': fmt, 'sequence': parsed}


def apply_table_patches(candidate_boot, patches):
    """Permit other reviewed BOOT patches, but never overwrite unexpected tables."""
    out = bytearray(candidate_boot)
    occupied = set()
    for patch in patches:
        offset = boot_offset(patch['address'])
        old, new = bytes.fromhex(patch['old_hex']), bytes.fromhex(patch['new_hex'])
        need(len(old) == len(new) and 0 <= offset <= len(out) - len(old), 'table patch bounds')
        need(not occupied.intersection(range(offset, offset + len(old))), 'overlapping table patches')
        need(out[offset:offset + len(old)] == old, 'table patch preimage')
        occupied.update(range(offset, offset + len(old)))
        out[offset:offset + len(old)] = new
    return bytes(out)


def build(boot, seq_archive, bank_archive, source_archive, *, compact_equal_seq=False):
    need(type(compact_equal_seq) is bool, 'explicit boolean compact option')
    for key, data in [('boot', boot), ('seq', seq_archive), ('bank', bank_archive), ('source', source_archive)]:
        need(sha(data) == EXPECTED[key], 'exact input identity: ' + key)
    for ptr, target in [(0x8008629C, PAIR), (0x800862A0, CONTROL),
                        (0x800862A4, TABLES['seq']), (0x800862A8, TABLES['bank'])]:
        need(struct.unpack_from('<I', boot, boot_offset(ptr))[0] == target, 'table pointer identity')
    need(boot[boot_offset(PAIR):boot_offset(PAIR) + 47 * 4] ==
         b''.join(struct.pack('<HH', i, i) for i in range(47)), 'paired identity mapping')
    old = {'seq': split_contiguous(seq_archive, table(boot, TABLES['seq'])),
           'bank': split_contiguous(bank_archive, table(boot, TABLES['bank']))}
    new = {key: list(value) for key, value in old.items()}
    selected = {}
    for index, record in REPLACEMENTS.items():
        seq, bank, metadata = source_pair(source_archive, record)
        need(len(seq) <= max(map(len, old['seq'])) and len(bank) <= max(map(len, old['bank'])),
             'replacement exceeds existing archive maximum (not a full SPU proof)')
        new['seq'][index], new['bank'][index] = seq, bank
        selected[index] = {'source_record': record, 'source_seq_sha256': sha(seq),
                           'source_bank_sha256': sha(bank), 'format': metadata}
    outputs, patches, tuples = {}, [], []
    for key in ('seq', 'bank'):
        data, rows = (compact_selected_equal_seq(new[key]) if key == 'seq' and compact_equal_seq
                      else repack(new[key]))
        need(extract_bounded(data, rows) == new[key], 'all table contents preserved')
        outputs[key] = data
        address = TABLES[key]; offset = boot_offset(address)
        patches.append({'address': address, 'old_hex': boot[offset:offset + COUNT * 8].hex(),
                        'new_hex': b''.join(struct.pack('<II', *row) for row in rows).hex()})
        for i, ((old_offset, old_size), (offset, size)) in enumerate(zip(table(boot, address), rows)):
            need(i in REPLACEMENTS or new[key][i] == old[key][i], 'other music modified')
            tuples.append({'file_id': 12 if key == 'seq' else 13, 'index': i,
                           'old_offset': old_offset, 'old_length': old_size, 'offset': offset,
                           'length': size, 'sha256': sha(new[key][i]), 'changed_content': i in REPLACEMENTS})
    outputs['boot'] = apply_table_patches(boot, patches)
    report = {'schema': 'srw-new-two-native-bgm-replacements-v1', 'input_sha256': dict(EXPECTED),
              'outputs': {key: {'bytes': len(data), 'sha256': sha(data)} for key, data in outputs.items()},
              'selected': selected, 'table_patches': patches, 'all_47_request_tuples_per_archive': tuples,
              'equal_seq_alias': ({'retained_index': 10, 'alias_index': 45, 'bytes_saved': 15559,
                                   'content_sha256': sha(new['seq'][10]),
                                   'content_preserved': True, 'scope': 'exact source-verified pair only'}
                                  if compact_equal_seq else None),
              'other_music_preserved': 45, 'pair_and_volume_priority_controls_preserved': True,
              'cache_contract': 'New immutable archive hashes and ALL 47 tuples must replace the old media profile; reset on cold boot/media identity change; never reuse old-version cached sectors by file ID alone.',
              'media_contract': 'Not an ISO edit. Caller must revalidate old owners/extents, directory sizes, sector-rounded allocation, audio track, EDC/ECC and readback before publishing. Do not truncate grown bank archive.',
              'limits': ['No actual NEW playback/SPU allocation/loop test', 'No media generated',
                         'Original imported SEQ tempo/events and VAB bytes preserved; NEW playback controls unchanged']}
    return outputs, report
