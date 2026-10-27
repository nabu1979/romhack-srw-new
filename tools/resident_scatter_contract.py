# SPDX-License-Identifier: MIT
"""Bounded proposal for a NEW resident extension; NOT an executable loader.

The accepted 64 KiB core and its zero-initialized state/data window retain
addresses. A second code extent is loaded after that old window. This module
only validates a build manifest and models copy/CRC/initialization boundaries;
it does not change BIOS I/O, publication, or the production loader.
"""
import hashlib
import zlib

BASE = 0x80200000
CORE_SIZE = 0x10000
OLD_ZERO = (0x80210000, 0x8023D000)
EXT_BASE = OLD_ZERO[1]
EXT_MAX = 0x4000
NEW_DATA_MAX = 0x10000
CHUNK_MAX = 0x8000
RAM_END = 0x80800000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def span(start, end, name):
    require(isinstance(start, int) and isinstance(end, int), name + ': integer bounds')
    require(BASE <= start < end <= RAM_END and start % 4 == end % 4 == 0,
            name + ': aligned owned RAM bounds')
    return start, end


def checksum(data):
    return {'sha256': hashlib.sha256(data).hexdigest(), 'crc32': zlib.crc32(data)}


def build(core, extension, *, metadata_bytes, payload_bytes):
    """Describe exactly two file-contiguous but RAM-separated code extents."""
    require(isinstance(core, bytes) and len(core) == CORE_SIZE, 'exact legacy core size')
    require(isinstance(extension, bytes) and 0 < len(extension) <= EXT_MAX and len(extension) % 4 == 0,
            'bounded aligned extension')
    require(isinstance(metadata_bytes, int) and isinstance(payload_bytes, int) and
            metadata_bytes > 0 and payload_bytes > 0 and
            metadata_bytes % 4 == payload_bytes % 4 == 0 and
            metadata_bytes + payload_bytes <= NEW_DATA_MAX, 'bounded new metadata/payload')
    code_end = EXT_BASE + len(extension)
    metadata = [code_end, code_end + metadata_bytes]
    payload = [metadata[1], metadata[1] + payload_bytes]
    extents = []
    offset = 0
    for name, destination, blob in [('legacy_core', BASE, core), ('extension_code', EXT_BASE, extension)]:
        extents.append(dict(name=name, file_offset=offset, destination=destination,
                            size=len(blob), **checksum(blob)))
        offset += len(blob)
    image = core + extension
    chunks = []
    for extent in extents:
        for local in range(0, extent['size'], CHUNK_MAX):
            size = min(CHUNK_MAX, extent['size'] - local)
            file_offset = extent['file_offset'] + local
            chunks.append(dict(file_offset=file_offset, destination=extent['destination'] + local,
                               size=size, crc32=zlib.crc32(image[file_offset:file_offset + size])))
    manifest = dict(schema='new-resident-scatter-proposal-v1', executable_loader=False,
                    production_supported=False, file_size=len(image), file_sha256=hashlib.sha256(image).hexdigest(),
                    code_extents=extents, chunks=chunks, old_zero=list(OLD_ZERO),
                    metadata=metadata, payload=payload,
                    zero_ranges=[list(OLD_ZERO), metadata, payload],
                    publication_rule='All copied extents verified and initialization successful before any hook store')
    validate(manifest, image)
    return manifest


def validate(m, image):
    require(m.get('schema') == 'new-resident-scatter-proposal-v1' and
            m.get('executable_loader') is False and m.get('production_supported') is False,
            'proposal only, not production support')
    require(isinstance(image, bytes) and m['file_size'] == len(image) and
            m['file_sha256'] == hashlib.sha256(image).hexdigest(), 'exact file identity')
    require(m['old_zero'] == list(OLD_ZERO), 'legacy zero window unchanged')
    e = m['code_extents']
    require(len(e) == 2, 'exactly two code extents')
    require((e[0]['name'], e[0]['file_offset'], e[0]['destination'], e[0]['size']) ==
            ('legacy_core', 0, BASE, CORE_SIZE), 'legacy placement unchanged')
    require((e[1]['name'], e[1]['file_offset'], e[1]['destination']) ==
            ('extension_code', CORE_SIZE, EXT_BASE), 'extension placement/file offset')
    require(0 < e[1]['size'] <= EXT_MAX and e[1]['size'] % 4 == 0, 'extension limit')
    require(len(image) == CORE_SIZE + e[1]['size'], 'no omitted or trailing file bytes')
    spans = [(BASE, BASE + CORE_SIZE), OLD_ZERO]
    for extent in e:
        start, size, offset = extent['destination'], extent['size'], extent['file_offset']
        span(start, start + size, extent['name'])
        blob = image[offset:offset + size]
        require(extent['crc32'] == zlib.crc32(blob) and extent['sha256'] == hashlib.sha256(blob).hexdigest(),
                'extent identity')
    ext_span = (EXT_BASE, EXT_BASE + e[1]['size'])
    metadata = span(*m['metadata'], 'metadata')
    payload = span(*m['payload'], 'payload')
    require(metadata[0] == ext_span[1] and payload[0] == metadata[1] and
            payload[1] - metadata[0] <= NEW_DATA_MAX, 'bounded contiguous new data')
    spans.extend([ext_span, metadata, payload])
    ordered = sorted(spans)
    require(all(a[1] <= b[0] for a, b in zip(ordered, ordered[1:])), 'no span aliases')
    require(m['zero_ranges'] == [list(OLD_ZERO), list(metadata), list(payload)], 'only explicit data zero ranges')
    expected = []
    for extent in e:
        for local in range(0, extent['size'], CHUNK_MAX):
            size = min(CHUNK_MAX, extent['size'] - local)
            off = extent['file_offset'] + local
            expected.append(dict(file_offset=off, destination=extent['destination'] + local,
                                 size=size, crc32=zlib.crc32(image[off:off + size])))
    require(m['chunks'] == expected and len(expected) == 3, 'exact bounded contiguous file/scatter chunks')
    return True


def copy_and_initialize_model(m, image, memory):
    """Copy into a caller-owned model dict; no BIOS/GPU/hook execution claimed.

    Returns a new memory map only after all source/copy CRC checks. Existing
    memory, including old state, is unchanged if validation raises.
    """
    validate(m, image)
    out = dict(memory)
    for chunk in m['chunks']:
        off, size, dest = chunk['file_offset'], chunk['size'], chunk['destination']
        staging = image[off:off + size]
        require(len(staging) == size and zlib.crc32(staging) == chunk['crc32'], 'source chunk CRC')
        out.update((dest + i, value) for i, value in enumerate(staging))
    for extent in m['code_extents']:
        copied = bytes(out[extent['destination'] + i] for i in range(extent['size']))
        require(checksum(copied) == {'sha256': extent['sha256'], 'crc32': extent['crc32']}, 'copied destination CRC')
    for lo, hi in m['zero_ranges']:
        out.update((p, 0) for p in range(lo, hi))
    return out
