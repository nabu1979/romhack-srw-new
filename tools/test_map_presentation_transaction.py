# SPDX-License-Identifier: MIT
"""Real CPU lease+native GPU primitives; explicit synthetic DMA/frame fixtures."""
import unittest
from native_mips import words,signed
import map_presentation_transaction as tx
import map_vram_transaction as gpu
import map_display_lease as lease
from test_map_vram_transaction import Fixture as GPUFixture,BASE as GPU_BASE,STATE as GPU_STATE,BUFFER,TEXTURE,STOP,SP
BASE=0x805c0000;STATE=0x805c2000;LEASE_BASE=0x80590000;LEASE_STATE=0x80598000
POOL=0x805a0000;OLDPOOL=0x80069504;PAL=0x80065504

class Fixture:
    def __init__(self):
        self.f=GPUFixture(TEXTURE);self.m=m=self.f.m
        gb,_=gpu.generate(GPU_BASE,GPU_STATE,BUFFER,rect=(322,8,60,240),texture_source=TEXTURE)
        lb,la,c=lease.generate(base=LEASE_BASE,state=LEASE_STATE,pool=POOL,texture=TEXTURE,
          palette0=0x805b0000,tiles=0x805b1000,frames=0x805b3000,palette7=0x805b4000,end=0x805c0000)
        self.entries=dict(gpu=GPU_BASE,setup=la.labels['setup'],palette_only=la.labels['restore_palette_only'],restore=la.labels['restore'])
        tb,_=tx.generate(BASE,STATE,GPU_STATE,LEASE_STATE,self.entries)
        for p,b in [(GPU_BASE,gb),(LEASE_BASE,lb),(BASE,tb)]:m.code.update(words(b,p));m.memory.update({p+i:v for i,v in enumerate(b)})
        for p,n in [(STATE,64),(LEASE_STATE,lease.STATE_BYTES),(POOL,lease.POOL_BYTES)]:
            for i in range(n):m.put(p+i,0,1)
        for i in range(lease.POOL_BYTES):m.put(OLDPOOL+i,(i*17+3)&255,1)
        for i in range(512):m.put(PAL+i,(i+7)&255,1);m.put(c['palette0']+i,(i+1)&255,1)
        for p,n,_ in lease.FIELDS:
            for i in range(n):m.put(p+i,(p+i*3)&255,1)
        for p,v in [(0x80116328,OLDPOOL),(0x80100E38,PAL),(0x80116178,PAL),(0x800851AC,11),(0x80079BC4,(8<<16)|322),(0x80079BC8,(240<<16)|60)]:m.put(p,v)
        self.fields={p:bytes(m.get(p+i,1)for i in range(n))for p,n,_ in lease.FIELDS}
        self.oldpool=bytes(m.get(OLDPOOL+i,1)for i in range(lease.POOL_BYTES));self.pal=bytes(m.get(PAL+i,1)for i in range(512))
        self.events=[];self.last_frame=0;self.palette_callbacks=[]
    def frame(self,n,complete_dma=True):
        # Explicit frame/callback fixture, NOT native palette/GPU execution.
        assert n>self.last_frame;self.last_frame=n
        if complete_dma:self.f.hardware_complete()
        self.palette_callbacks.append(n)
    def call(self,op,frame,token=7,owner=9):
        m=self.m;m.pc=BASE;m.next_pc=BASE+4;m.r=[i*0x10203 for i in range(32)];m.r[0]=0
        m.r[4:8]=[op,token,owner,frame];m.r[29]=SP;m.r[31]=STOP;before=m.r.copy();mask=m.get(0x1f801074,2);m.writes=[];ret=None
        for _ in range(300000):
            if m.pc==STOP:break
            if m.pc in (0x80053904,0x800536b0):
                assert m.get(0x1f801074,2)==0
                m.primitive='backup'if m.pc==0x80053904 else('upload'if m.r[5]==TEXTURE else'restore')
                self.events.append((frame,m.primitive));ret=m.r[31]
            if ret==m.pc:
                if m.r[2]==0:self.f.pending=m.primitive
                m.primitive=None;ret=None
            for name in ('setup','palette_only','restore'):
                if m.pc==self.entries[name]:self.events.append((frame,name))
            if m.pc==0x8004a84c:m.r[2]=100;m.pc=m.r[31];m.next_pc=m.pc+4
            elif m.pc==0x80054564:
                assert m.fail_transfer or m.fail_readback;m.r[2]=1;m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:raise AssertionError('budget')
        assert not m.load_hazards and m.get(0x1f801074,2)==mask
        assert all(m.r[i]==before[i]for i in [*range(16,24),29,30,31])
        assert bytes(m.get(OLDPOOL+i,1)for i in range(lease.POOL_BYTES))==self.oldpool
        ranges=[(STATE,STATE+64),(GPU_STATE,GPU_STATE+32),(LEASE_STATE,LEASE_STATE+lease.STATE_BYTES),
                (SP-1024,SP),(PAL,PAL+512),(0x800613b8,0x800613c0),(0x1f801074,0x1f801076),
                (0x1f801810,0x1f801818),(0x1f8010a0,0x1f8010ac)]+[(p,p+n)for p,n,_ in lease.FIELDS]
        assert all(any(lo<=p<p+n<=hi for lo,hi in ranges)for p,n,v in m.writes)
        return signed(m.r[2])
    def acquire(self):
        for frame in range(1,15):
            self.frame(frame);r=self.call(0,frame)
            if r==1:return frame
            assert r==0
        raise AssertionError('acquire timeout')

class TransactionTests(unittest.TestCase):
    def test_real_components_full_acquire_palette_restore_and_next_owner(self):
        f=Fixture();original=f.f.vram;frame=f.acquire()
        self.assertEqual(f.m.get(STATE),tx.ACQUIRED);self.assertEqual(f.f.vram,f.f.texture)
        self.assertEqual(f.m.get(0x80116328),POOL)
        uploadframe=next(n for n,s in f.events if s=='upload');self.assertGreater(frame,uploadframe+1)
        for n in range(frame+1,frame+16):
            f.frame(n);r=f.call(1,n)
            if r==1:break
            self.assertEqual(r,0)
        else:self.fail('restore did not complete')
        self.assertEqual(f.m.get(STATE),tx.DONE);self.assertEqual(f.f.vram,original)
        for p,v in f.fields.items():self.assertEqual(bytes(f.m.get(p+i,1)for i in range(len(v))),v)
        self.assertEqual(bytes(f.m.get(PAL+i,1)for i in range(512)),f.pal)
        paletteframe=next(n for n,s in f.events if s=='palette_only')
        cpuframe=max(n for n,s in f.events if s=='restore');self.assertGreater(cpuframe,paletteframe+1)
        f.frame(n+1);self.assertEqual(f.call(0,n+1,token=8,owner=10),0)
    def test_setup_reject_fences_and_retires_without_any_loadimage(self):
        f=Fixture();original=f.f.vram
        # Binding mismatch causes original lease.setup to reject before writes.
        f.m.put(0x800851AC,75)
        for n in range(1,10):
            f.frame(n);r=f.call(0,n)
            if r==-1:break
            self.assertEqual(r,0)
        else:self.fail('clean rejection not reached')
        self.assertEqual(f.m.get(STATE),tx.CLEAN_DONE);self.assertEqual(f.m.get(GPU_STATE),0)
        self.assertEqual([s for _,s in f.events if s in ('backup','upload','restore')],['backup'])
        self.assertEqual(f.f.vram,original);self.assertEqual(f.m.get(LEASE_STATE),0)
    def test_negative_backup_and_active_upload_fault_retain(self):
        for when in ('backup','upload'):
            f=Fixture()
            for n in range(1,10):
                f.frame(n)
                if when=='backup' or f.m.get(STATE)==tx.UPLOAD:f.m.fail_transfer=True
                r=f.call(0,n)
                if r==-2:break
                self.assertEqual(r,0)
            self.assertEqual(f.m.get(STATE),tx.FAULT);events=len(f.events)
            self.assertEqual(f.call(0,n+1),-2);self.assertEqual(len(f.events),events)
            if when=='upload':self.assertEqual(f.m.get(LEASE_STATE),1)
    def test_wrong_owner_busy_and_same_frame_are_non_destructive(self):
        f=Fixture();f.frame(1);f.call(0,1);before=bytes(f.m.get(STATE+i,1)for i in range(64))
        self.assertEqual(f.call(0,2,owner=10),-2);self.assertEqual(bytes(f.m.get(STATE+i,1)for i in range(64)),before)
        self.assertEqual(f.call(0,1),0);self.assertEqual(bytes(f.m.get(STATE+i,1)for i in range(64)),before)
        f.m.put(STATE+20,1);self.assertEqual(f.call(0,2),0);self.assertEqual(f.m.get(STATE+20),1)
    def test_active_task_blocks_return_and_fault_keeps_lease(self):
        f=Fixture();n=f.acquire();f.m.put(POOL+32*256+0xf0,0x805b0000)
        f.frame(n+1);self.assertEqual(f.call(1,n+1),-2)
        self.assertEqual(f.m.get(STATE),tx.FAULT);self.assertEqual(f.m.get(LEASE_STATE),1)
        self.assertEqual(f.m.get(0x80116328),POOL)
        self.assertFalse(any(s=='restore'for _,s in f.events))
    def test_clean_reject_then_fresh_owner_and_gpu_negative_retains(self):
        f=Fixture();f.m.put(0x800851AC,75)
        for n in range(1,10):
            f.frame(n);r=f.call(0,n)
            if r==-1:break
        self.assertEqual(r,-1);self.assertEqual(f.call(0,n),-1)
        f.m.put(0x800851AC,11);f.frame(n+1)
        self.assertEqual(f.call(0,n+1,token=8,owner=10),0)
        self.assertEqual(f.m.get(STATE+4),8);self.assertEqual(f.m.get(STATE+8),10)
    def test_bounds(self):
        e={'gpu':0x80560000,'setup':0x80590000,'palette_only':0x80590100,'restore':0x80590200}
        with self.assertRaises(ValueError):tx.generate(BASE,BASE+4,GPU_STATE,LEASE_STATE,e)
        with self.assertRaises(ValueError):tx.generate(BASE,STATE,STATE+4,LEASE_STATE,e)

if __name__=='__main__':unittest.main()
