# SPDX-License-Identifier: MIT
"""Self-authored native MIPS/state-machine tests; no ROM, pad IRQ or game hooks."""
import itertools,random,unittest
from native_mips import Machine,words
import early_confirmation_buffer as c
BASE,STATE,SP,STOP=0x80207000,0x80214000,0x801FF000,0x81234560
class Reference:
    def __init__(self):self.s=[0]*6
    def call(self,name,x=0):
        active,prev,armed,pending,consumed,busy=self.s
        if busy:return 0
        if name=='reset':self.s=[0]*6;return 1
        if name=='begin':
            if active:return 0
            self.s=[1,x,int(x==0),0,0,0];return 1
        if active!=1:return 0
        if name=='consume':self.s=[0,prev,0,0,1,0];return pending
        self.s[1]=x
        if pending==0x40:return pending
        if x==0:self.s[2]=1;return pending
        if x not in(0x20,0x40,0x80):self.s[2:4]=[0,0];return 0
        if not(x&~prev):return pending
        if x==0x40 and pending:self.s[3]=x;return x
        if not armed:return pending
        self.s[2]=0
        if not pending or x==0x40:self.s[3]=x
        return self.s[3]
class BufferTests(unittest.TestCase):
    def setUp(self):
        self.blob,self.asm=c.generate(BASE,STATE);self.m=Machine(words(self.blob,BASE),BASE);self.ref=Reference()
        for off in range(0,c.STATE_SIZE,4):self.m.put(STATE+off,0)
    def call(self,name,x=0):
        m=self.m;m.r=[0x12345600+i for i in range(32)];m.r[0]=0;m.r[4]=x;m.r[29]=SP;m.r[31]=STOP
        m.hi=0xABCDEF01;m.lo=0x98765432;before=m.r[:];mem=dict(m.memory);m.writes=[]
        m.pc=self.asm.labels[name];m.next_pc=m.pc+4
        for _ in range(500):
            if m.pc==STOP:break
            m.step()
        else:self.fail('native step budget')
        expected=self.ref.call(name,x);self.assertEqual(m.r[2],expected)
        before[2]=expected;self.assertEqual(m.r,before);self.assertEqual((m.hi,m.lo),(0xABCDEF01,0x98765432))
        self.assertEqual([m.get(STATE+i*4)for i in range(6)],self.ref.s)
        clean=lambda d:{a:v for a,v in d.items()if not(STATE<=a<STATE+c.STATE_SIZE or SP-16<=a<SP)}
        self.assertEqual(clean(mem),clean(m.memory));self.assertFalse(m.load_hazards)
        for addr,size,_ in m.writes:self.assertTrue(STATE<=addr and addr+size<=STATE+c.STATE_SIZE or SP-16<=addr and addr+size<=SP)
        return expected
    def test_first_held_release_once_second_consume(self):
        for val in(0x20,0x80,0x40):
            self.call('reset');self.call('begin',val)
            for _ in range(12):self.assertEqual(self.call('sample',val),0)
            self.call('sample',0);self.assertEqual(self.call('sample',val),val)
            for _ in range(12):self.assertEqual(self.call('sample',val),val)
            self.assertEqual(self.call('consume'),val);self.assertEqual(self.call('consume'),0)
            self.assertEqual(self.call('sample',val),0)
    def test_cancel_overrides_and_is_sticky(self):
        for val in(0x20,0x80):
            self.call('reset');self.call('begin',0);self.call('sample',val)
            self.assertEqual(self.call('sample',0x40),0x40)
            for x in(0,0x20,0,0x80,0xA0,0x10):self.assertEqual(self.call('sample',x),0x40)
            self.assertEqual(self.call('consume'),0x40)
    def test_mixed_and_direction_invalidate(self):
        for x in(1,0x10,0xA0,0xC0,0x60,0xFFFF,0x10000):
            self.call('reset');self.call('begin',0);self.call('sample',0x80)
            self.assertEqual(self.call('sample',x),0);self.assertEqual(self.call('sample',0x20),0)
            self.call('sample',0);self.assertEqual(self.call('sample',0x20),0x20)
    def test_rebegin_noactive_and_busy_are_transparent(self):
        self.call('sample',0x80);self.call('consume');self.call('begin',0)
        self.assertEqual(self.call('begin',0x80),0)
        self.m.put(STATE+c.BUSY,1);self.ref.s[5]=1
        for name in('begin','sample','consume','reset'):
            before=dict(self.m.memory);self.call(name,0x40)
            self.assertEqual({k:v for k,v in self.m.memory.items()if STATE<=k<STATE+c.STATE_SIZE}, {k:v for k,v in before.items()if STATE<=k<STATE+c.STATE_SIZE})
        self.m.put(STATE+c.BUSY,0);self.ref.s[5]=0;self.call('reset')
    def test_exhaustive_short_sequences(self):
        for seq in itertools.product((0,0x20,0x80,0x40,0xA0),repeat=3):
            self.call('reset');self.call('begin',seq[0])
            for x in seq:self.call('sample',x)
            self.call('consume');self.call('consume')
    def test_random_operation_reference(self):
        rng=random.Random(27010)
        for _ in range(1200):self.call(rng.choice(('begin','sample','sample','sample','consume','reset')),rng.choice((0,0x20,0x40,0x80,0xA0,0x10)))
    def test_deterministic_bounds(self):
        self.assertEqual(c.generate(BASE,STATE)[0],self.blob)
        for base,state in((BASE+1,STATE),(BASE,STATE+1),(0x80214000,STATE),(0x80800000,STATE),(BASE,0x807FFFF0)):
            with self.assertRaises((ValueError,AssertionError)):c.generate(base,state)
if __name__=='__main__':unittest.main()
