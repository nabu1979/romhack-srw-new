# SPDX-License-Identifier: MIT
"""Actual native transfer primitives/DrawSync, explicit timer/MMIO/DMA model.
No GPU hardware execution; synthetic DMA bytes are not VRAM-integrity proof.
"""
import unittest,hashlib
from pathlib import Path
from native_mips import Machine,words,signed
from map_vram_transaction import *
ROOT=Path(__file__).resolve().parents[1];BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
BASE=0x80560000;STATE=0x80561000;BUFFER=0x80562000;TEXTURE=0x80570000;STOP=0x81234560;SP=0x807fe000

class HardwareModel(Machine):
    poll_fault=False;inject_queue_on_mask=False;primitive=None;fail_transfer=False;fail_readback=False;readback_command=False;dma_active=False;gpu_busy=False
    def get(self,p,n=4):
        if p==0x1f801814:
            if self.gpu_busy or (self.primitive and self.fail_transfer):return 0
            if self.fail_readback and self.readback_command:return 0x04000000
            return 0x0c000000
        if p==0x1f8010a8:return 0x01000000 if self.dma_active else 0
        return super().get(p,n)
    def put(self,p,v,n=4):
        super().put(p,v,n)
        if p==0x1f801074 and v==0 and self.inject_queue_on_mask:super().put(0x800613a4,1)
        if p==0x1f8010a8 and v&0x01000000:self.dma_active=True
        if p==0x1f801810 and v==0xc0000000:self.readback_command=True

class Fixture:
    def __init__(self,texture_source=None):
        self.texture_source=texture_source
        if not BOOT.is_file():raise unittest.SkipTest('private original unavailable')
        b=BOOT.read_bytes();assert hashlib.sha256(b).hexdigest()=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
        blob,self.asm=generate(BASE,STATE,BUFFER,texture_source=texture_source);c=words(b[2048:],0x80030000);c.update(words(blob,BASE))
        self.m=HardwareModel(c,BASE,[0]*32);self.m.memory.update({0x80030000+i:v for i,v in enumerate(b[2048:])})
        self.m.memory.update({BASE+i:v for i,v in enumerate(blob)})
        for p in range(STATE,STATE+32):self.m.put(p,0,1)
        for p,v in GUARDS.items():self.m.put(p,v)
        self.m.put(0x800612a2,0,1);self.m.put(0x800613a4,0);self.m.put(0x800613a8,0)
        self.texture=bytes((i*13+41)&255 for i in range(BUFFER_BYTES))
        if texture_source is not None:self.m.memory.update({texture_source+i:v for i,v in enumerate(self.texture)})
        self.m.put(0x1f801074,0x145,2)
        self.events=[];self.pending=None;self.vram=bytes((i*17+3)&255 for i in range(BUFFER_BYTES))
    def hardware_complete(self):
        m=self.m
        if self.pending=='backup':
            for i,v in enumerate(self.vram):m.put(BUFFER+i,v,1)
        elif self.pending in ('restore','upload'):
            src=self.texture_source if self.pending=='upload' else BUFFER
            self.vram=bytes(m.get(src+i,1)for i in range(BUFFER_BYTES))
        self.pending=None;m.dma_active=False
    def invoke(self,op,frame,token=7,owner=9):
        m=self.m;m.pc=BASE;m.next_pc=BASE+4;m.r=[(i*0x10203)&0xffffffff for i in range(32)];m.r[0]=0
        m.r[4:8]=[op,token,frame,owner];m.r[29]=SP;m.r[31]=STOP;before=m.r.copy();m.writes=[]
        saved_mask=m.get(0x1f801074,2)
        primitive_return=None
        for _ in range(10000):
            if m.pc==STOP:break
            if m.pc in (0x80053904,0x800536b0):
                assert m.get(0x1f801074,2)==0
                assert m.r[4]==STATE+24
                expected_source=self.texture_source if op==3 else BUFFER
                assert m.r[5]==expected_source
                assert tuple(m.get(STATE+24+i*2,2)for i in range(4))==(2,8,60,240)
                m.primitive='backup'if m.pc==0x80053904 else('upload'if m.r[5]==self.texture_source else'restore')
                self.events.append(('primitive',m.pc));primitive_return=m.r[31]
            if primitive_return==m.pc:
                self.events.append(('primitive_return',signed(m.r[2])))
                if m.r[2]==0:self.pending=m.primitive
                m.primitive=None;primitive_return=None
            if m.pc==0x800543e8:
                assert m.get(0x1f801074,2)==0
                self.events.append(('native_poll',m.r[4]))
                if m.poll_fault:  # explicit defensive negative-return fault injection
                    m.r[2]=0xffffffff;m.pc=m.r[31];m.next_pc=m.pc+4
                    continue
            if m.pc in (0x80053ccc,0x80052150,0x800521b4):raise AssertionError('unsafe wrapper/enqueue reached')
            if m.pc==0x8004a84c: # VSync(-1) time query only; real wait/IRQ absent
                assert m.r[4]==0xffffffff;m.r[2]=100;m.pc=m.r[31];m.next_pc=m.pc+4
            elif m.pc==0x80054564: # explicit injected timeout: no fake successful transfer
                assert m.fail_transfer or m.fail_readback;self.events.append(('timeout_model',1));m.r[2]=1
                m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:raise AssertionError('instruction budget')
        assert m.r[29]==before[29]and m.r[31]==before[31]
        assert all(m.r[i]==before[i]for i in range(16,24)) and m.r[30]==before[30]
        assert not m.load_hazards
        assert m.get(0x1f801074,2)==saved_mask
        mask_writes=[v for p,n,v in m.writes if p==0x1f801074]
        assert mask_writes in ([],[0,saved_mask]),mask_writes
        ranges=[(STATE,STATE+32),(SP-512,SP),(0x800613b8,0x800613c0),
                (0x1f801810,0x1f801818),(0x1f8010a0,0x1f8010ac),(0x1f801074,0x1f801076)]
        assert all(any(lo<=p<p+n<=hi for lo,hi in ranges)for p,n,v in m.writes)
        return signed(m.r[2])

class VramTransactionTests(unittest.TestCase):
    def test_backup_restore_native_primitives_separate_frames(self):
        f=Fixture();original=f.vram
        self.assertEqual(f.invoke(0,10),0);self.assertEqual(f.m.get(STATE),BACKUP_PENDING)
        self.assertTrue(f.m.dma_active);self.assertEqual(f.m.get(0x1f8010a0),BUFFER)
        self.assertEqual(f.m.get(0x1f8010a4),(450<<16)|16) # 450 blocks *16 words=28800B
        n=len(f.events);self.assertEqual(f.invoke(2,10),0);self.assertEqual(f.invoke(2,9),0);self.assertEqual(len(f.events),n)
        self.assertEqual(f.invoke(0,11),-1);self.assertEqual(f.invoke(2,11),0);self.assertEqual(f.m.get(STATE+16),0)
        f.hardware_complete();self.assertEqual(f.invoke(2,12),1);self.assertEqual(f.m.get(STATE+16),1)
        f.vram=bytes([99])*BUFFER_BYTES
        self.assertEqual(f.invoke(1,13),0);self.assertEqual(f.invoke(1,14),-1)
        self.assertEqual(f.invoke(2,14),0);f.hardware_complete()
        self.assertEqual(f.invoke(2,15),1);self.assertEqual(f.vram,original)
        self.assertEqual(f.m.get(STATE),RESTORED);self.assertEqual(f.m.get(STATE+16),0)
        self.assertEqual([e[1]for e in f.events if e[0]=='primitive'],[0x80053904,0x800536b0])
    def test_backup_timeout_caught_no_valid_no_retry(self):
        f=Fixture();f.m.fail_transfer=True
        self.assertEqual(f.invoke(0,1),-1);self.assertIn(('primitive_return',-1),f.events)
        self.assertEqual(f.m.get(STATE),UNCERTAIN);self.assertEqual(f.m.get(STATE+16),0)
        n=len(f.events);self.assertEqual(f.invoke(0,2),-1);self.assertEqual(len(f.events),n)
        self.assertFalse(f.m.dma_active)
    def test_backup_read_ready_timeout_after_gpu_command(self):
        f=Fixture();f.m.fail_readback=True
        self.assertEqual(f.invoke(0,1),-1)
        self.assertTrue(f.m.readback_command);self.assertFalse(f.m.dma_active)
        self.assertIn(('primitive_return',-1),f.events)
        self.assertEqual(f.m.get(STATE),UNCERTAIN);self.assertEqual(f.m.get(STATE+16),0)
    def test_restore_timeout_retains_old_backup_and_ownership(self):
        f=Fixture();f.invoke(0,1);f.hardware_complete();f.invoke(2,2);f.m.fail_transfer=True
        self.assertEqual(f.invoke(1,3),-1);self.assertIn(('primitive_return',-1),f.events)
        self.assertEqual(f.m.get(STATE),UNCERTAIN);self.assertEqual(f.m.get(STATE+16),1)
        n=len(f.events);self.assertEqual(f.invoke(1,4),-1);self.assertEqual(len(f.events),n)
    def test_queue_and_gpu_busy_do_not_issue(self):
        f=Fixture();f.m.put(0x800613a4,1);self.assertEqual(f.invoke(0,1),0);self.assertFalse(f.events)
        f.m.put(0x800613a4,0);f.m.gpu_busy=True;self.assertEqual(f.invoke(0,2),0)
        self.assertFalse(any(e[0]=='primitive'for e in f.events));self.assertEqual(f.m.get(STATE),0)
    def test_wrong_owner_token_rect_or_api_rejected(self):
        f=Fixture();f.invoke(0,1);n=len(f.events)
        for token,owner in [(8,9),(7,10),(0,9)]:self.assertEqual(f.invoke(2,2,token,owner),-1)
        self.assertEqual(len(f.events),n);self.assertEqual(f.m.get(STATE),BACKUP_PENDING)
        f.m.put(STATE+24,0);self.assertEqual(f.invoke(2,2),-1);self.assertEqual(len(f.events),n)
        for addr in GUARDS:
            g=Fixture();g.m.put(addr,0);self.assertEqual(g.invoke(0,1),-1);self.assertFalse(g.events)
        g=Fixture();g.m.put(0x800612a2,1,1);self.assertEqual(g.invoke(0,1),-1);self.assertFalse(g.events)
    def test_busy_and_missing_backup(self):
        f=Fixture();self.assertEqual(f.invoke(1,1),-1);self.assertFalse(f.events)
        f.m.put(STATE+20,1);self.assertEqual(f.invoke(0,1),-1);self.assertEqual(f.m.get(STATE+20),1)
    def test_irq_mask_exact_restoration_and_queue_resample(self):
        for mask in (0,1,0x145,0x7ff):
            f=Fixture();f.m.put(0x1f801074,mask,2)
            self.assertEqual(f.invoke(0,1),0);self.assertEqual(f.m.get(0x1f801074,2),mask)
            f.hardware_complete();self.assertEqual(f.invoke(2,2),1)
            self.assertEqual(f.m.get(0x1f801074,2),mask)
        f=Fixture();f.m.inject_queue_on_mask=True
        self.assertEqual(f.invoke(0,1),0);self.assertFalse(f.events)
        self.assertEqual(f.m.get(0x1f801074,2),0x145)
    def test_upload_phase_source_backup_preservation_and_restore(self):
        f=Fixture(TEXTURE);original=f.vram
        self.assertEqual(f.invoke(3,1),-1);self.assertFalse(f.events)
        f.invoke(0,2);f.hardware_complete();f.invoke(2,3)
        backup=bytes(f.m.get(BUFFER+i,1)for i in range(BUFFER_BYTES))
        self.assertEqual(backup,original)
        self.assertEqual(f.invoke(3,4),0);self.assertEqual(f.m.get(STATE),UPLOAD_PENDING)
        self.assertEqual(f.m.get(STATE+16),1);self.assertEqual(f.m.get(0x1f8010a0),TEXTURE)
        self.assertEqual(f.invoke(3,5),-1);self.assertEqual(f.invoke(1,5),-1)
        self.assertEqual(f.invoke(2,4),0);self.assertEqual(f.invoke(2,5),0)
        f.hardware_complete();self.assertEqual(f.invoke(2,6),1)
        self.assertEqual(f.m.get(STATE),UPLOADED);self.assertEqual(f.vram,f.texture)
        self.assertEqual(f.m.get(STATE+16),1)
        self.assertEqual(bytes(f.m.get(BUFFER+i,1)for i in range(BUFFER_BYTES)),backup)
        self.assertEqual(bytes(f.m.get(TEXTURE+i,1)for i in range(BUFFER_BYTES)),f.texture)
        self.assertEqual(f.invoke(3,7),-1)
        self.assertEqual(f.invoke(1,7),0);self.assertEqual(f.m.get(0x1f8010a0),BUFFER)
        f.hardware_complete();self.assertEqual(f.invoke(2,8),1);self.assertEqual(f.vram,original)
        self.assertEqual([e[1]for e in f.events if e[0]=='primitive'],[0x80053904,0x800536b0,0x800536b0])
    def test_upload_negative_is_uncertain_and_optional_source_absence(self):
        f=Fixture(TEXTURE);f.invoke(0,1);f.hardware_complete();f.invoke(2,2)
        f.m.fail_transfer=True;self.assertEqual(f.invoke(3,3),-1)
        self.assertEqual(f.m.get(STATE),UNCERTAIN);self.assertEqual(f.m.get(STATE+16),1)
        n=len(f.events);self.assertEqual(f.invoke(3,4),-1);self.assertEqual(f.invoke(1,4),-1)
        self.assertEqual(len(f.events),n)
        g=Fixture();g.invoke(0,1);g.hardware_complete();g.invoke(2,2)
        n=len(g.events);self.assertEqual(g.invoke(3,3),-1);self.assertEqual(len(g.events),n)
        self.assertEqual(g.m.get(STATE),BACKED_UP)
    def test_fence_only_complete_states_no_transfer_or_phase_change(self):
        f=Fixture(TEXTURE)
        self.assertEqual(f.invoke(4,0),-1)
        f.invoke(0,1);self.assertEqual(f.invoke(4,2),-1)
        f.hardware_complete();f.invoke(2,3)
        for phase,frame in [(BACKED_UP,4),(UPLOADED,8),(RESTORED,12)]:
            self.assertEqual(f.m.get(STATE),phase)
            n=sum(e[0]=='primitive'for e in f.events);valid=f.m.get(STATE+16)
            f.m.gpu_busy=True;self.assertEqual(f.invoke(4,frame),0)
            f.m.gpu_busy=False;self.assertEqual(f.invoke(4,frame),1)
            self.assertEqual(f.m.get(STATE),phase);self.assertEqual(f.m.get(STATE+16),valid)
            self.assertEqual(sum(e[0]=='primitive'for e in f.events),n)
            self.assertEqual(f.invoke(4,frame,owner=99),-1)
            if phase==BACKED_UP:
                f.invoke(3,5);self.assertEqual(f.invoke(4,6),-1)
                f.hardware_complete();f.invoke(2,7)
            elif phase==UPLOADED:
                f.invoke(1,9);self.assertEqual(f.invoke(4,10),-1)
                f.hardware_complete();f.invoke(2,11)
    def test_fence_negative_poll_is_uncertain_with_mask_restored(self):
        f=Fixture();f.invoke(0,1);f.hardware_complete();f.invoke(2,2)
        f.m.poll_fault=True;self.assertEqual(f.invoke(4,3),-1)
        self.assertEqual(f.m.get(STATE),UNCERTAIN);self.assertEqual(f.m.get(STATE+16),1)
        self.assertEqual(f.invoke(4,4),-1)
    def test_texture_compile_alias_contract(self):
        for source in (BASE,STATE,BUFFER,BUFFER+4,0x80170000,0x807ffffc,TEXTURE+1):
            with self.assertRaises(ValueError):generate(BASE,STATE,BUFFER,texture_source=source)
    def test_compile_contract(self):
        for args in [(0x80100000,STATE,BUFFER),(BASE,BASE+8,BUFFER),(BASE,STATE,STATE),(BASE,STATE,0x807ffffc)]:
            with self.assertRaises(ValueError):generate(*args)
        for rect in [(0,0,60,240),(2,8,64,240),(962,264,60,256)]:
            with self.assertRaises(ValueError):generate(BASE,STATE,BUFFER,rect)

if __name__=='__main__':unittest.main()
