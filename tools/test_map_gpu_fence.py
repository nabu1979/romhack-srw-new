# SPDX-License-Identifier: MIT
"""Native DrawSync(1) empty software queue/status predicate, not actual GPU I/O."""
import unittest
from pathlib import Path
from native_mips import Machine, words
from resident_loader import ORIGINAL_SHA, sha
ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
STOP=0x81234560

def check_poll(dma_active,gpu_ready):
    b=BOOT.read_bytes();assert sha(b)==ORIGINAL_SHA
    regs=[0]*32;regs[4]=1;regs[29]=0x801ff000;regs[31]=STOP
    m=Machine(words(b[2048:],0x80030000),0x80051f28,regs)
    m.memory.update({0x80030000+i:v for i,v in enumerate(b[2048:])})
    m.put(0x800612a2,0,1) # original debug logging off
    m.put(0x800613a4,3);m.put(0x800613a8,3) # software queue empty only
    m.put(0x1f8010a8,0x01000000 if dma_active else 0)
    m.put(0x1f801814,0x04000000 if gpu_ready else 0)
    for _ in range(150):
        if m.pc==STOP:break
        m.step()
    else:raise AssertionError('poll boundary')
    assert not m.load_hazards
    assert m.r[2]==int(dma_active or not gpu_ready)
    assert all(0x801fef00<=a<0x801ff000 for a,n,v in m.writes)
    assert 0x800543e8 in m.executed
    assert 0x80053fb0 not in m.executed # queue-drain callback excluded
    return {'dma_active':dma_active,'gpu_ready':gpu_ready,'return':m.r[2],
            'instructions':len(m.executed),'load_hazards':len(m.load_hazards)}

@unittest.skipUnless(BOOT.is_file(),'private original unavailable')
class FenceTests(unittest.TestCase):
    def test_empty_queue_still_requires_dma_idle_and_gpu_ready(self):
        for dma in (False,True):
            for ready in (False,True):
                with self.subTest(dma=dma,ready=ready):check_poll(dma,ready)
if __name__=='__main__':unittest.main()
