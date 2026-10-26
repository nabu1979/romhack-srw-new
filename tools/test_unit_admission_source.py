# SPDX-License-Identifier: MIT
"""Source-backed unit bounds and recipient mapping; not a complete admission hook."""
import unittest
from test_combat_commit_native import BOOT, MAP, run_commit
MAPBASE, COUNT, STRIDE = 0x80100E3C, 72, 32

def machine():
    return run_commit(BOOT.read_bytes(),MAP.read_bytes(),[(0x40000,230,0,7,1)],initialize_only=True)[0]

def span(m,start,stop):
    m.pc=start;m.next_pc=start+4;first=len(m.executed)
    for _ in range(6000):
        if m.pc==stop:break
        m.step()
    else:raise AssertionError('budget')
    assert not m.load_hazards
    return m.executed[first:]

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class UnitAdmissionSourceTests(unittest.TestCase):
    def test_actual_initialization_sizes_and_all72_sentinels(self):
        m=machine()
        # Original native argument-loading instructions for BIOS memset calls.
        self.assertEqual(m.code[0x800B9008],0x34060900)
        self.assertEqual(m.code[0x800B9030],0x34065B20)
        self.assertEqual(0x900,COUNT*STRIDE)
        self.assertEqual(0x5B20,COUNT*0x144)
        m.put(MAPBASE-1,0xA5,1);m.put(MAPBASE+0x900,0x5A,1)
        first=len(m.writes);pcs=span(m,0x800B9034,0x800B9054)
        actual=[(a,n,v)for a,n,v in m.writes[first:]]
        self.assertEqual(actual,[(MAPBASE+i*32,1,255)for i in range(71,-1,-1)])
        self.assertEqual(m.get(MAPBASE-1,1),0xA5);self.assertEqual(m.get(MAPBASE+0x900,1),0x5A)
    def test_native_scan_skips_empty_or_unavailable_slots_through71(self):
        for unavailable in(False,True):
            m=machine()
            for i in range(COUNT):
                m.put(MAPBASE+i*32,10 if unavailable else 255,1)
                m.put(MAPBASE+i*32+12,(1<<21)if unavailable else 0)
            pcs=span(m,0x80153978,0x80153A4C)
            self.assertEqual(pcs.count(0x8015398C),72)
            self.assertEqual(m.r[23],72)
    def test_native_linked_recipient_prefix_before_any_writer(self):
        for linked in(False,True):
            m=machine();m.put(0x8015BA9C,71,1)
            m.put(MAPBASE+71*32+11,1 if linked else 0,1)
            m.put(MAPBASE+71*32+13,70,1)
            first=len(m.writes);span(m,0x8014E6A0,0x8014E6DC)
            self.assertEqual(m.r[7],70 if linked else 71)
            self.assertEqual(m.writes[first:],[])

if __name__=='__main__':unittest.main()
