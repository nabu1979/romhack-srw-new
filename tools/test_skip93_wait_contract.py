# SPDX-License-Identifier: MIT
"""Bounded native VM yield/reentry contract, not display or production hooks.

The pending callback and externally selected completion callback are explicit
synthetic fixtures. No GPU/audio completion, ownership or cancellation is inferred.
"""
import unittest
from test_combat_commit_native import BOOT, MAP, run_commit, UNITS, ROLE_IDS, RECORD
from skip_core import IP, OPCODE, DEPTH, STACK
from resident_loader import Asm
from native_mips import words

FRAME, DISPATCH, RETURN = 0x800B6E90, 0x800B6E98, 0x81234560
BRANCH = 0x800C9FD0
CONDITION = 0x8010174C

def fixture(caller, depth):
    m, _ = run_commit(BOOT.read_bytes(), MAP.read_bytes(), [(0x40000,230,0,7,1)], initialize_only=True)
    assert m.get(0x800F76D8 + 0x93 * 4) == BRANCH
    m.put(IP, 0x80074046); m.put(OPCODE, 0x93); m.put(DEPTH, depth)
    m.put(0x800FDCFC, 0); m.put(CONDITION, 0xA5A5A5A1)
    for i in range(16): m.put(STACK + i*4, 0x80116000 + i*4)
    m.put(STACK + (depth-1)*4, caller)
    return m

def protected(m):
    return (bytes(m.get(RECORD+i,1) for i in range(160)),
            tuple(m.get(UNITS+u*0x144) for u in ROLE_IDS),
            bytes(m.get(0x80116188+i,1) for i in range(2)),
            bytes(m.get(STACK+i,1) for i in range(64)),
            bytes(m.get(0x800FED60+i,1) for i in range(256)), m.get(CONDITION))

def callback(m, completed):
    # Model-local code substitution only. Completion is externally selected by
    # the test, NOT a fabricated game event. It mirrors v002 local93 ABI.
    a = Asm(BRANCH)
    if completed:
        a.li('a1',0x80074048); a.li('at',0x80100000)
        a.sw('a1',-0x23B8,'at'); a.li('v0',0xF000)
        a.li('v1',2); a.li('a0',0); a.jr('ra')
    else:
        a.li('v0',0); a.jr('ra')
    m.code.update(words(a.finish(), BRANCH))

def run_frame(m, stop_at_caller=False):
    m.pc=FRAME; m.next_pc=FRAME+4; m.r[31]=RETURN
    first=len(m.executed); boundaries=[]
    for _ in range(2000):
        if m.pc==RETURN: break
        if m.pc==DISPATCH:
            point=(m.get(OPCODE),m.get(IP)); boundaries.append(point)
            if stop_at_caller and point[1] in (0x80116F9A,0x80117341): break
        m.step()
    else: raise AssertionError('native VM instruction budget')
    return m.executed[first:],boundaries

def verify(caller, depth, waits=3):
    m=fixture(caller,depth); before=protected(m)
    frame_abi={i:m.r[i] for i in list(range(16,24))+[28,29,30]}
    callback(m,False); pending=[]
    for _ in range(waits):
        pcs,boundaries=run_frame(m)
        assert m.pc==RETURN and m.r[2]==0
        assert (m.get(OPCODE),m.get(IP),m.get(DEPTH))==(0x93,0x80074046,depth)
        assert protected(m)==before
        assert all(m.r[i]==value for i,value in frame_abi.items())
        assert pcs.count(BRANCH)==1 and 0x80140374 not in pcs
        assert boundaries==[(0x93,0x80074046)]
        pending.append(len(pcs))
    callback(m,True); pcs,boundaries=run_frame(m,True)
    assert protected(m)==before and m.get(DEPTH)==depth-1
    assert pcs.count(0x800B72CC)==1 and 0x80140374 not in pcs
    assert boundaries==[(0x93,0x80074046),(8,0x80074049),
                        ((0x20,0x80116F9A) if caller==0x80116F99 else (0x0F,0x80117341))]
    # Differential against the same local-return callback without any waits:
    # all registers and VM state at caller are exactly equal.
    direct=fixture(caller,depth); callback(direct,True); run_frame(direct,True)
    assert m.r==direct.r and m.lo==direct.lo and m.hi==direct.hi
    assert (m.get(IP),m.get(OPCODE),m.get(DEPTH),m.get(0x800FDCFC))==tuple(direct.get(x)for x in(IP,OPCODE,DEPTH,0x800FDCFC))
    assert protected(m)==protected(direct)
    assert not m.load_hazards and not direct.load_hazards
    return {'caller':hex(caller),'depth':depth,'pending_frames':waits,
            'pending_frame_instructions':pending,'completion_instructions':len(pcs),
            'boundaries':[[hex(op),hex(ip)]for op,ip in boundaries],
            'protected_state_unchanged':True,'all_GPR_equal_to_no_wait_local_return':True,
            'original_08_executed':True,'calculation_3C_reexecution':False}

@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private originals unavailable')
class Skip93WaitTests(unittest.TestCase):
    def test_counter_three_pending_frames_then_original_return(self):
        for depth in (1,3,16):
            with self.subTest(depth=depth): verify(0x80116F99,depth)
    def test_player_three_pending_frames_then_original_return(self):
        for depth in (1,3,16):
            with self.subTest(depth=depth): verify(0x80117340,depth)

if __name__=='__main__': unittest.main()
