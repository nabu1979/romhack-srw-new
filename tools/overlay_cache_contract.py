"""Synthetic overlay-cache contract model, NOT a ROM hook or runtime cache.

No game data, addresses, CD emulation or timing claims. Callers explicitly model
successful native I/O; completing a loader wrapper alone does not establish it.
"""
from dataclasses import dataclass
from hashlib import sha256


@dataclass(frozen=True)
class Layout:
    overlay_id: int
    file_id: int
    packed_length: int
    sector_length: int
    decoded_length: int
    bss_length: int
    source: int
    destination: int

    def __post_init__(self):
        if not (0 < self.packed_length <= self.sector_length
                and self.decoded_length > 0 and self.bss_length >= 0):
            raise ValueError('invalid layout')
        if min(self.source, self.destination) < 0:
            raise ValueError('invalid address')


@dataclass(frozen=True)
class Context:
    disc: str
    mapping: str
    mode: int
    generation: int


@dataclass(frozen=True)
class Entry:
    packed: bytes
    decoded: bytes
    digest: bytes


class Cache:
    """Two-phase fill and guarded lookup; fallback means execute native loader.

    The model never executes fallback itself. Same-ID returns 'same' without
    restoring data; callers still execute native BSS/ID/return tail.
    """
    def __init__(self):
        self.entries = {}
        self.pending = None
        self.epoch = 0

    def invalidate(self):
        self.entries.clear()
        self.pending = None
        self.epoch += 1

    def begin_fill(self, context, layout, *, busy=False, ram_ready=True):
        if busy or not ram_ready or self.pending is not None:
            self.invalidate()
            return None
        self.entries.pop((context, layout), None)  # A refill must not expose stale success.
        token = object()
        self.pending = (token, self.epoch, context, layout)
        return token

    def finish_fill(self, token, packed, decoded, *, io_complete, decode_complete):
        pending = self.pending
        if pending is None or token is not pending[0]:
            return False
        self.pending = None
        _, epoch, context, layout = pending
        if (epoch != self.epoch or not io_complete or not decode_complete
                or len(packed) != layout.sector_length
                or len(decoded) != layout.decoded_length):
            return False
        packed, decoded = bytes(packed), bytes(decoded)
        entry = Entry(packed, decoded, sha256(packed + decoded).digest())
        self.entries[(context, layout)] = entry  # Publish only complete image.
        return True

    def lookup(self, context, layout, current_id, *, busy=False, ram_ready=True):
        if busy or not ram_ready or self.pending is not None:
            self.invalidate()
            return 'fallback', None
        if current_id == layout.overlay_id:
            return 'same', None
        entry = self.entries.get((context, layout))
        if entry is None:
            return 'fallback', None
        if (len(entry.packed) != layout.sector_length
                or len(entry.decoded) != layout.decoded_length
                or sha256(entry.packed + entry.decoded).digest() != entry.digest):
            self.entries.pop((context, layout), None)
            return 'fallback', None
        return 'hit', entry


def restore_hit(memory, metadata, layout, entry):
    """Restore exact packed extent (including padding), pristine image, 5 words.

    memory is a synthetic sparse byte-address dictionary. Native-tail behavior
    is deliberately separate so same-ID calls also receive BSS initialization.
    """
    for base, data in ((layout.source, entry.packed),
                       (layout.destination, entry.decoded)):
        memory.update((base + i, value) for i, value in enumerate(data))
    metadata[:] = [layout.destination, layout.source,
                   layout.destination + layout.decoded_length,
                   layout.source + layout.packed_length, layout.decoded_length]


def native_tail(memory, layout):
    start = layout.destination + layout.decoded_length
    # Native routines clear floor(length/4) words, not an arbitrary byte tail.
    for address in range(start, start + (layout.bss_length // 4) * 4):
        memory[address] = 0
    return layout.overlay_id, 0x6001
