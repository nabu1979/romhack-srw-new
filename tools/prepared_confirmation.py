# SPDX-License-Identifier: MIT
"""Prepared-before-visible confirmation, explicit resident integration API.

The original music handler/child and downstream decision IPs remain native.
The seven-byte player preparation sequence is reordered only after the normal
MAP identity check.  No early-input queue or CD/main sampling hook is used.
This module is not independently installable and is not gameplay validation.

Audit boundary: F9 selection is the untouched native handler. UI action3's
hit-rate helper is read-only and direct UI stores do not overlap its selection
inputs. The text interpreter uses descriptor-indirect writes; a complete
non-alias proof requires valid live UI data and is NOT claimed here. Synthetic
music tests establish return/selection behavior, not that live UI dependency.
The unchanged native music child owns completion; no CD-duration timeout is
introduced. Counter FA preparation remains at its original caller.
"""
import hashlib
import struct
from map_decode_cache import RETURN as DECODER_RETURN
from resident_loader import Asm, need
import mapped_final_prompt_adapter as legacy
from skip_core import IP, OPCODE, DEPTH, STACK, OVERLAY

MAP_BASE = 0x80116370
MAP_SHA = '32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
PREPARATION = 0x80117312
BEFORE = bytes.fromhex('0e 02 03 0c 0f 1b f9')
AFTER = bytes.fromhex('0f 1b f9 0e 02 03 0c')
PLAYER_PUBLICATION_IP = 0x80117316
COUNTER_READY_IP = 0x801174CD
# Window0's early 0E01/show operations precede dynamic text construction.
# Keep construction/selection side effects, but expose the record only once
# action3 (and counter setup5) has returned to its following native wait.
SHOW_SITES = (0x801172F3, 0x801174B3)
SHOW_BEFORE = bytes.fromhex('0e010100')
SHOW_AFTER = bytes.fromhex('0e010000')
PUBLISH_PENDING = 96  # after sixteen PREFIX words in the existing 128B owner
WINDOW_FLAGS = 0x800F83E4
DRAW_SYNC = 0x80051F28
FORMATTER_TABLE = 0x800FCE98
NATIVE_FORMATTER = 0x800E2B5C
NATIVE_INITIALIZER = 0x800DFDF4
FLUSH = 0x8005748C
SAVED = legacy.SAVED + ['t8', 't9', 'ra']
FRAME = 80


def reordered_map(original):
    """Host reference only: runtime installer performs the same seven stores."""
    need(hashlib.sha256(original).hexdigest() == MAP_SHA, 'exact original MAP')
    p = PREPARATION - MAP_BASE
    need(original[p:p+7] == BEFORE, 'player preparation preimage')
    out = bytearray(original)
    out[p:p+7] = AFTER
    for site in SHOW_SITES:
        off = site - MAP_BASE
        need(original[off:off+4] == SHOW_BEFORE, 'early window show preimage')
        out[off:off+4] = SHOW_AFTER
    return bytes(out)


def generate(base, adapter_state, adapter_entries, ready_address):
    """Wrap original adapter; pass returned entries to bridge and input hooks.

    observe is invoked at the existing single VM-dispatch hook. It establishes
    the same full-stack owner before the ready UI's first wait/poll, so a fresh
    first-poll Square no longer needs an extra neutral poll after publication.
    Carried held input is not converted into a decision. Native cancel remains.
    Counter choices are intentionally unchanged: nonzero rows set/reselect the
    action and return to the confirmation, while row value zero starts combat.
    """
    need(base % 4 == adapter_state % 4 == ready_address % 4 == 0, 'alignment')
    for n in ('observe', 'player', 'counter', 'reset', 'init'):
        need(n in adapter_entries, 'original adapter entry '+n)
    a = Asm(base)

    def save(name):
        a.label(name); a.add('sp', 'sp', -FRAME)
        for i, r in enumerate(SAVED): a.sw(r, i*4, 'sp')
        a.li('t6', adapter_state)

    def restore():
        for i, r in enumerate(SAVED): a.load(r, i*4, 'sp')
        a.add('sp', 'sp', FRAME)

    def read(p, r='t0', width=4):
        a.li('t9', p); a.load(r, 0, 't9', width)

    def equal(p, v, fail, width=4):
        read(p, width=width); a.li('t1', v); a.b(5, 't0', 't1', fail)

    def clear():
        for off in (legacy.ARMED, legacy.EVENT, legacy.KIND, legacy.COUNT, PUBLISH_PENDING):
            a.sw('zero', off, 't6')

    def context(kind, fail, prefix):
        equal(ready_address, 1, fail); equal(OVERLAY, 1, fail)
        read(DEPTH, 't2'); a.add('t0', 't2', -1)
        a.i(11, 't1', 't0', 16, 'sltiu'); a.b(4, 't1', 'zero', fail)
        a.shift(0, 't0', 't0', 2); a.li('t1', STACK)
        a.rr(33, 't0', 't0', 't1', 'addu'); a.load('t0', 0, 't0')
        if kind == legacy.COUNTER:
            a.li('t1', 0x80116F71); a.b(5, 't0', 't1', fail)
        else:
            a.li('t1', 0x801165B3); a.b(4, 't0', 't1', prefix+'_top_ok')
            a.li('t1', 0x801171CD); a.b(5, 't0', 't1', fail)
            a.label(prefix+'_top_ok')

    save('observe')
    read(OPCODE); a.li('t1', 0x0A); a.b(5, 't0', 't1', 'observe_prepare')
    read(IP); a.li('t1', 0x8011731A); a.b(4, 't0', 't1', 'publish_player')
    a.li('t1', 0x801174D1); a.b(5, 't0', 't1', 'observe_native')
    a.label('publish_counter'); context(legacy.COUNTER, 'observe_native', 'publish_counter')
    a.li('t4', legacy.COUNTER); a.jump('publish')
    a.label('publish_player'); context(legacy.PLAYER, 'observe_native', 'publish_player')
    a.li('t4', legacy.PLAYER)
    a.label('publish'); a.load('t0', PUBLISH_PENDING, 't6')
    a.b(5, 't0', 't4', 'observe_native')
    a.load('t0',legacy.KIND,'t6');a.b(5,'t0','t4','observe_native')
    a.load('t0',legacy.GEN,'t6');a.load('t1',legacy.OWNER_GEN,'t6');a.b(5,'t0','t1','observe_native')
    a.load('t0',legacy.COUNT,'t6');a.b(5,'t0','t2','observe_native')
    a.li('t3',STACK);a.add('t5','t6',legacy.PREFIX)
    a.label('publish_owner');a.load('t0',0,'t3');a.load('t1',0,'t5');a.b(5,'t0','t1','observe_native')
    a.add('t3','t3',4);a.add('t5','t5',4);a.add('t2','t2',-1);a.b(5,'t2','zero','publish_owner')
    # CPU text is complete, but LoadImage is queued: wait for the original
    # GPU queue before exposing the window, never for an arbitrary frame count.
    a.call('transfer_fence');a.li('t6',adapter_state)
    read(WINDOW_FLAGS); a.i(13, 't0', 't0', 1, 'ori')
    a.li('t9', WINDOW_FLAGS); a.sw('t0', 0, 't9')
    a.jump('observe_native')
    a.label('observe_prepare')
    equal(OPCODE, 0x0E, 'observe_native')
    read(IP); a.li('t1', PLAYER_PUBLICATION_IP)
    a.b(4, 't0', 't1', 'prepare_player')
    a.li('t1', COUNTER_READY_IP); a.b(5, 't0', 't1', 'observe_native')
    a.label('prepare_counter')
    context(legacy.COUNTER, 'prepare_clear', 'counter')
    # 0E/02/05/0C is the final setup operation immediately before native wait.
    for i, v in enumerate(bytes.fromhex('0e02050c')):
        equal(0x801174CC+i, v, 'prepare_clear', 1)
    for i,v in enumerate(SHOW_AFTER):equal(SHOW_SITES[1]+i,v,'prepare_clear',1)
    a.li('t4', legacy.COUNTER); a.jump('prepare')
    a.label('prepare_player')
    context(legacy.PLAYER, 'prepare_clear', 'player')
    for i, v in enumerate(AFTER): equal(PREPARATION+i, v, 'prepare_clear', 1)
    for i,v in enumerate(SHOW_AFTER):equal(SHOW_SITES[0]+i,v,'prepare_clear',1)
    a.li('t4', legacy.PLAYER)
    a.label('prepare')
    clear()
    a.sw('t4', PUBLISH_PENDING, 't6')
    # A new screen owns no key carried from its predecessor. The ordinary
    # mapped adapter can still arm later on release, without an input queue.
    a.sw('t4', legacy.KIND, 't6'); a.sw('t2', legacy.COUNT, 't6')
    a.load('t0', legacy.GEN, 't6'); a.sw('t0', legacy.OWNER_GEN, 't6')
    a.li('t3', STACK); a.add('t5', 't6', legacy.PREFIX)
    a.label('copy_owner'); a.load('t0', 0, 't3'); a.sw('t0', 0, 't5')
    a.add('t3', 't3', 4); a.add('t5', 't5', 4); a.add('t2', 't2', -1)
    a.b(5, 't2', 'zero', 'copy_owner')
    read(0x800FDE7C); a.i(12, 't0', 't0', 65535, 'andi')
    a.b(5, 't0', 'zero', 'prepare_done')
    read(0x800FE030); a.i(12, 't0', 't0', 65535, 'andi')
    a.b(5, 't0', 'zero', 'prepare_done')
    a.li('t0', 1); a.sw('t0', legacy.ARMED, 't6'); a.jump('prepare_done')
    a.label('prepare_clear'); clear()
    a.label('prepare_done'); restore(); a.jr('ra')
    a.label('observe_native'); a.sw('zero', PUBLISH_PENDING, 't6'); restore(); a.jump(adapter_entries['observe'])

    for name, kind, ip, op, reg in (
        ('player', legacy.PLAYER, 0x8011731F, 0x2A, 'a0'),
        ('counter', legacy.COUNTER, 0x801174D5, 0x0E, 'v1')):
        save(name)
        done = name+'_done'
        equal(IP, ip, done); equal(OPCODE, op, done)
        context(kind, done, name+'_input')
        if kind == legacy.PLAYER:
            a.li('t0', 1); a.b(5, 'a2', 't0', done)
        else:
            # Nonzero rows are native action/settings, not battle-start input.
            # Do not suppress their Circle after legacy ownership clears.
            read(0x80116180, width=1); a.li('t1', 0x80100D2C)
            a.rr(33, 't0', 't0', 't1', 'addu'); a.load('t0', 0, 't0', 1)
            a.li('t1', 0x800FDE18); a.rr(33, 't0', 't0', 't1', 'addu')
            a.load('t0', 0, 't0', 1); a.b(5, 't0', 'zero', done)
        # Native Circle uses mapped repeat bits. Do not let a Circle held at
        # screen arrival become an immediate confirmation. This changes only
        # the local register, not the game's shared input state or Cancel bit.
        a.load('t0', legacy.ARMED, 't6'); a.li('t1', 1)
        a.b(4, 't0', 't1', done)
        a.li('t0', 0xFFFFFFDF); a.rr(36, 't0', reg, 't0', 'and')
        a.sw('t0', SAVED.index(reg)*4, 'sp')
        a.label(done); restore(); a.jump(adapter_entries[name])
    save('reset'); a.sw('zero', PUBLISH_PENDING, 't6'); restore(); a.jump(adapter_entries['reset'])
    a.label('init'); a.jump(adapter_entries['init'])

    # Called only while all observer volatile registers are already saved.
    # DrawSync obeys callee-save ABI; preserve HI/LO explicitly as this hook
    # sits inside the VM dispatcher rather than at a C call boundary.
    a.label('transfer_fence'); a.add('sp','sp',-24);a.sw('ra',16,'sp')
    a.emit((8<<11)|16,'mfhi t0');a.sw('t0',0,'sp')
    a.emit((8<<11)|18,'mflo t0');a.sw('t0',4,'sp')
    a.li('a0',0);a.call(DRAW_SYNC)
    a.load('t0',0,'sp');a.load('t1',4,'sp')
    a.emit((8<<21)|17,'mthi t0');a.emit((9<<21)|19,'mtlo t1')
    a.load('ra',16,'sp');a.add('sp','sp',24);a.jr('ra')

    # Rebuild the native complete window AFTER music reused its raster backing.
    # Keep the early initializer for script/menu side effects; replay only the
    # exact player action3, preserving its already-established selection map.
    save('formatter')
    equal(IP,0x80117317,'formatter_fallback')
    equal(OPCODE,0x0e,'formatter_fallback')
    context(legacy.PLAYER,'formatter_fallback','formatter')
    equal(adapter_state+PUBLISH_PENDING,legacy.PLAYER,'formatter_fallback')
    for i,v in enumerate(AFTER):equal(PREPARATION+i,v,'formatter_fallback',1)
    # 100 selection bytes, original IP and active menu metadata on stack.
    a.add('sp','sp',-128)
    a.li('t0',0x800FDE18);a.add('t1','sp',0);a.li('t2',25)
    a.label('formatter_snapshot');a.load('t3',0,'t0');a.add('t0','t0',4);a.sw('t3',0,'t1')
    a.add('t1','t1',4);a.add('t2','t2',-1);a.b(5,'t2','zero','formatter_snapshot')
    read(IP);a.sw('t0',100,'sp')
    read(0x80116180,width=1);a.sw('t0',104,'sp')
    read(0x80100E34);a.sw('t0',108,'sp')
    a.li('t0',0x0c00);a.sw('t0',112,'sp')
    a.add('t0','sp',112);a.li('t9',IP);a.sw('t0',0,'t9')
    a.call(NATIVE_INITIALIZER)
    # Do not mutate a LoadImage source until its previous transfer completed.
    a.call('transfer_fence')
    a.li('t0',0x800FDE18);a.add('t1','sp',0);a.li('t2',25)
    a.label('formatter_restore_selection');a.load('t3',0,'t1');a.add('t1','t1',4);a.sw('t3',0,'t0')
    a.add('t0','t0',4);a.add('t2','t2',-1);a.b(5,'t2','zero','formatter_restore_selection')
    a.load('t0',100,'sp');a.li('t9',IP);a.sw('t0',0,'t9')
    a.load('t0',104,'sp');a.li('t9',0x80116180);a.i(40,'t0','t9',0,'sb')
    a.load('t0',108,'sp');a.li('t9',0x80100E34);a.sw('t0',0,'t9')
    a.add('sp','sp',128)
    a.label('formatter_fallback');restore();a.jump(NATIVE_FORMATTER)
    return a.finish(), a


def generate_postdecode(base, native_postdecode, ready_address):
    """Call the existing exact-CRC MAP installer, then reorder before return.

    Integration MUST replace the existing installer RA eligibility constant
    (original decoder RETURN) with this assembler after_native label, since
    this wrapper calls it from a new address. Preserve its other guards.
    The existing installer must target this module's player entry. Its READY
    is withheld again during the local seven-byte update, and republished only
    after FlushCache. Failure disables custom input and preserves native flow.
    No on-disc original MAP or compressed-data identity is changed.
    """
    post_saved = ['at','v0','v1','a0','a1','a2','a3'] + [f't{i}' for i in range(8)] + [f's{i}' for i in range(8)] + ['t8','t9','k0','k1','gp','fp','ra']
    a = Asm(base)
    a.label('entry'); a.add('sp', 'sp', -16); a.sw('t0', 0, 'sp')
    a.li('t0', DECODER_RETURN); a.b(5, 'ra', 't0', 'foreign_caller')
    a.load('t0', 0, 'sp'); a.sw('ra', 12, 'sp')
    a.call(native_postdecode)
    a.label('after_native')
    a.add('sp', 'sp', -128)
    for i, r in enumerate(post_saved): a.sw(r, i*4, 'sp')
    a.emit((8 << 11) | 16, 'mfhi t0'); a.sw('t0', 120, 'sp')
    a.emit((8 << 11) | 18, 'mflo t0'); a.sw('t0', 124, 'sp')
    a.li('t6', ready_address); a.load('t0', 0, 't6'); a.li('t1', 1)
    a.b(5, 't0', 't1', 'done'); a.sw('zero', 0, 't6')
    for i, v in enumerate(BEFORE):
        a.li('t9', PREPARATION+i); a.load('t0', 0, 't9', 1)
        a.li('t1', v); a.b(5, 't0', 't1', 'done')
    for site in SHOW_SITES:
        for i,v in enumerate(SHOW_BEFORE):
            a.li('t9',site+i);a.load('t0',0,'t9',1);a.li('t1',v);a.b(5,'t0','t1','done')
    for i, v in enumerate(AFTER):
        a.li('t9', PREPARATION+i); a.li('t0', v); a.i(40, 't0', 't9', 0, 'sb')
    for site in SHOW_SITES:
        a.li('t9',site+2);a.i(40,'zero','t9',0,'sb')
    a.call(FLUSH); a.li('t6', ready_address); a.li('t0', 1); a.sw('t0', 0, 't6')
    a.label('done')
    a.load('t0', 120, 'sp'); a.emit((8 << 21) | 17, 'mthi t0')
    a.load('t0', 124, 'sp'); a.emit((8 << 21) | 19, 'mtlo t0')
    for i, r in enumerate(post_saved): a.load(r, i*4, 'sp')
    a.add('sp', 'sp', 128); a.load('ra', 12, 'sp'); a.add('sp', 'sp', 16); a.jr('ra')
    a.label('foreign_caller'); a.load('t0', 0, 'sp'); a.add('sp', 'sp', 16)
    a.jump(native_postdecode)
    return a.finish(), a


def postdecode_core_edits(core_blob, core_base, old_player_target,
                          new_player_target, after_native):
    """Return exact unique word replacements; caller applies through scatter.

    Limit search to the old postdecode component, not arbitrary entire media.
    The RA pair is followed by bne ra,t7; the target pair by the PATCH writer.
    """
    def pair(register,value):
        a=Asm(0);a.li(register,value);return a.finish()
    edits=[]
    for register,before,after in (
        ('t7',DECODER_RETURN,after_native),
        ('t0',(2<<26)|((old_player_target>>2)&0x3ffffff),
         (2<<26)|((new_player_target>>2)&0x3ffffff))):
        oldbytes=pair(register,before);newbytes=pair(register,after)
        need(len(oldbytes)==len(newbytes)==8,'fixed-width constant pair')
        offsets=[i for i in range(0,len(core_blob)-7,4) if core_blob[i:i+8]==oldbytes]
        need(len(offsets)==1,'unique postdecode constant '+register)
        offset=offsets[0]
        for i in (0,4):
            beforeword=struct.unpack_from('<I',oldbytes,i)[0]
            afterword=struct.unpack_from('<I',newbytes,i)[0]
            if beforeword!=afterword:edits.append((core_base+offset+i,beforeword,afterword))
    return edits
