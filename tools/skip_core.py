# SPDX-License-Identifier: MIT
"""Experimental held-at-animation-entry skip, NOT a confirmation-button latch.

Only the observed MAP1 / first caller is eligible. All other calls execute the
original 93 handler. Requires the separately verified expanded-RAM loader;
this module never patches a disc or publishes hooks by itself. Synthetic tests
are not gameplay validation. Button mapping and input timing need live testing.
"""
import struct
from resident_loader import Asm, ORIGINAL_SHA, MEM8_SHA, sha, need, make_contract

ENTRY = 0x80200000
HOOK = 0x800C9FD0
PREIMAGE = (0x3C028010, 0x8C42174C)
IP, OPCODE, DEPTH = 0x800FDC48, 0x800FDC4C, 0x800FDCF4
STACK, OVERLAY, HELD, CONDITION = 0x800FDCA8, 0x8010289C, 0x800FDE14, 0x8010174C
BUTTON_MASK = 0x80
FRAME = 16
SAVED = ('t0', 't1', 't2')


def generate():
    a = Asm(ENTRY)
    a.add('sp', 'sp', -FRAME)
    for i, r in enumerate(SAVED): a.sw(r, i * 4, 'sp')

    def read(address):
        a.li('t0', address)
        a.load('t1', 0, 't0')

    def equal(address, value):
        read(address)
        a.li('t2', value)
        a.b(5, 't1', 't2', 'fallback')

    def restore():
        for i, r in enumerate(SAVED): a.load(r, i * 4, 'sp')
        a.add('sp', 'sp', FRAME)

    read(CONDITION)
    a.i(12, 't1', 't1', 1, 'andi')
    a.b(4, 't1', 'zero', 'fallback')
    equal(IP, 0x80074046)
    equal(OPCODE, 0x93)
    # Actual MAP wrapper: 800BE82C lw / 800BE86C sw at 8010289C.
    equal(OVERLAY, 1)
    read(DEPTH)
    # Unsigned (depth - 1) < 16 admits only depth 1..16, before stack access.
    a.add('t1', 't1', -1)
    a.i(11, 't2', 't1', 16, 'sltiu')
    a.b(4, 't2', 'zero', 'fallback')
    a.shift(0, 't1', 't1', 2)
    a.li('t0', STACK)
    a.rr(33, 't0', 't0', 't1', 'addu')
    a.load('t1', 0, 't0')
    a.li('t2', 0x80116F99)
    a.b(5, 't1', 't2', 'fallback')
    read(HELD)
    a.i(12, 't1', 't1', BUTTON_MASK, 'andi')
    a.b(4, 't1', 'zero', 'fallback')
    restore()
    # Same architected outputs as native93 with displacement 2 rather than 3.
    a.li('a1', 0x80074048)
    a.li('at', 0x80100000)
    a.sw('a1', -0x23B8, 'at')
    a.li('v0', 0xF000)
    a.li('v1', 2)
    a.li('a0', 0)
    a.jr('ra')
    a.label('fallback')
    restore()
    for w in PREIMAGE: a.emit(w, 'replay original93 prologue')
    a.jump(HOOK + 8)
    blob = a.finish()
    need(0 < len(blob) <= 0x10000, 'Core ownership bound')
    return blob, a


def contract(original, target):
    """Authenticate originals and delegate all-or-none publication to loader."""
    need(sha(original) == ORIGINAL_SHA, 'Exact original BOOT hash required')
    offset = 2048 + HOOK - 0x80030000
    need(struct.unpack_from('<II', original, offset) == PREIMAGE, 'Native93 preimage')
    need(sha(target) == MEM8_SHA, 'Reviewed SetMem8 target required')
    core, _ = generate()
    jump = (2 << 26) | ((ENTRY >> 2) & 0x3FFFFFF)
    patches = [(HOOK, PREIMAGE[0], jump), (HOOK + 4, PREIMAGE[1], 0)]
    # Stateless core has no initialization entry or metadata. Loader CRC,
    # alias probe, preimages and FlushCache must succeed before publication.
    return core, make_contract(target, MEM8_SHA, core, patches,
                               ENTRY, ENTRY + len(core))
