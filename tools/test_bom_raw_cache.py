# SPDX-License-Identifier: MIT
"""Native generated helper with explicit SDK/read/CRC boundaries, no real I/O."""
import unittest,struct,zlib
from pathlib import Path
from native_mips import Machine,words
import bom_raw_cache as b
from resident_loader import R
BASE,CRC_ENTRY,ACQUIRE,RELEASE=0x8023D000,0x80500000,0x8023F000,0x8023F100
STATE,PAYLOAD=0x80241000,0x80242000
SP=0x801FF000
ROOT=Path(__file__).resolve().parents[1]

def fixture():
    p=ROOT/'private/inputs/main/disc/original (Track 1).bin'
    if not p.exists():raise unittest.SkipTest('Private original Track1 unavailable')
    with p.open('rb')as f:
        parts=[]
        for n in range(18):f.seek((30717+n)*2352+24);parts.append(f.read(2048))
    raw=b''.join(parts)
    assert len(raw)==b.SIZE and zlib.crc32(raw)==b.CRC
    return raw

class Harness:
    def __init__(self,raw,real_crc=False):
        self.real_crc=real_crc;self.crc_entry=CRC_ENTRY;crcblob=None
        if real_crc:
            import map_asset_preflight as asset
            crcblob,ca=asset.generate();self.crc_entry=ca.labels['crc']
        self.raw=raw;self.blob,self.asm=b.generate(BASE,self.crc_entry,ACQUIRE,RELEASE,state=STATE,payload=PAYLOAD)
        self.m=Machine(words(self.blob,BASE),self.asm.labels['entry'])
        self.m.memory.update({BASE+i:x for i,x in enumerate(self.blob)})
        if crcblob:
            self.m.code.update(words(crcblob,ca.base));self.m.memory.update({ca.base+i:x for i,x in enumerate(crcblob)})
        for p in range(STATE,STATE+b.STATE_SIZE,4):self.m.put(p,0)
        for p,v in zip(b.FIELDS,(0x80070000,7,3,0)):self.m.put(p,v)
        for i,v in enumerate(b.DIR_WORDS):self.m.put(b.DIRECTORY+4*i,v)
        for p in range(b.DEST,b.DEST+65536):self.m.put(p,0xa7,1)
        self.native=0;self.acquire=0;self.release=0;self.crcs=0;self.locked=False;self.irq=0x1d
        self.fail_native=False;self.fail_acquire=False;self.fail_release=False;self.drift_crc=False
    def ret(self,result,v1=None):
        m=self.m;ra=m.r[31]
        for r in [1,*range(2,16),24,25]:m.r[r]=0xbad00000+r
        m.r[2]=result&0xffffffff
        if v1 is not None:m.r[3]=v1
        m.pc=ra;m.next_pc=ra+4
    def run(self,**changes):
        m=self.m;m.r=[0x10000+i for i in range(32)];m.r[0]=0;m.r[29]=SP;m.r[31]=b.ISSUER;m.r[4]=b.FILE;m.r[5]=b.DEST
        for reg,value in changes.items():m.r[R[reg]]=value
        stop=m.r[31];m.put(SP+0x10,b.PARENT);before=m.r[:];m.pc=self.asm.labels['entry'];m.next_pc=m.pc+4
        count=0;w=len(m.writes);tail=bytes(m.get(p,1)for p in range(b.DEST+b.SIZE,b.DEST+65536))
        while m.pc!=stop:
            count+=1;assert count<1500000
            if m.pc==b.NATIVE:
                assert not self.locked;self.native+=1
                if not self.fail_native:
                    for i,x in enumerate(self.raw):m.put(b.DEST+i,x,1)
                self.ret(0xffffffff if self.fail_native else b.DEST,0x56781234)
            elif m.pc==self.crc_entry and not self.real_crc:
                assert not self.locked;self.crcs+=1
                crc=zlib.crc32(bytes(m.get(m.r[4]+i,1)for i in range(m.r[5])))
                if self.drift_crc:m.put(b.FIELDS[1],m.get(b.FIELDS[1])+1);self.drift_crc=False
                self.ret(crc)
            elif m.pc==ACQUIRE:
                assert not self.locked;self.acquire+=1
                if not self.fail_acquire:self.locked=True;self.saved_irq=self.irq;self.irq=0
                self.ret(0 if self.fail_acquire else 1)
            elif m.pc==RELEASE:
                assert self.locked;self.release+=1;self.locked=False;self.irq=self.saved_irq
                self.ret(0 if self.fail_release else 1)
            else:m.step()
        assert not self.locked and self.irq==0x1d and not m.load_hazards
        for r in ['sp','ra','gp','fp']+[f's{i}'for i in range(8)]:assert m.r[R[r]]==before[R[r]],r
        assert bytes(m.get(p,1)for p in range(b.DEST+b.SIZE,b.DEST+65536))==tail
        return dict(result=m.r[2],v1=m.r[3],instructions=count,writes=m.writes[w:])

class BomCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.raw=fixture()
    def test_cold_warm_and_tail(self):
        h=Harness(self.raw);cold=h.run();self.assertEqual(h.native,1);self.assertEqual(h.m.get(STATE),1)
        self.assertEqual(cold['v1'],0x56781234)
        h.m.put(b.DEST,0xdeadbeef);warm=h.run();self.assertEqual(h.native,1);self.assertEqual(warm['result'],b.DEST)
        self.assertEqual(bytes(h.m.get(b.DEST+i,1)for i in range(b.SIZE)),self.raw)
        self.assertEqual(bytes(h.m.get(PAYLOAD+i,1)for i in range(b.SIZE)),self.raw)
        self.assertEqual(h.m.get(STATE+4),0)
    def test_unknown_busy_directory_and_native_failure(self):
        for kind in ('issuer','file','dest','busy','directory','native_failure','epoch0','epochmax','root0','rootunaligned','rootlow','roothigh','gen0','genmax','mediamax'):
            h=Harness(self.raw);kw={}
            if kind=='issuer':kw['ra']=0x80012340
            if kind=='file':kw['a0']=0x26
            if kind=='dest':kw['a1']=b.DEST+4
            if kind=='busy':h.m.put(STATE+4,1)
            if kind=='directory':h.m.put(b.DIRECTORY,0)
            if kind=='native_failure':h.fail_native=True
            if kind=='epoch0':h.m.put(b.FIELDS[2],0)
            if kind=='epochmax':h.m.put(b.FIELDS[2],0xffffffff)
            if kind.startswith('root'):
                h.m.put(b.FIELDS[0],dict(root0=0,rootunaligned=0x80072541,rootlow=0x7ffffffc,roothigh=0x80200000)[kind])
            if kind in ('gen0','genmax'):h.m.put(b.FIELDS[1],0 if kind=='gen0' else 0xffffffff)
            if kind=='mediamax':h.m.put(b.FIELDS[3],0xffffffff)
            result=h.run(**kw)
            self.assertEqual(h.native,1);self.assertEqual(h.m.get(STATE),0)
            self.assertEqual(result['result'],0xffffffff if kind=='native_failure'else b.DEST)
            self.assertEqual(result['v1'],0x56781234)
            if kind=='busy':self.assertEqual(h.m.get(STATE+4),1)
    def test_corruption_context_and_guards_fall_back(self):
        for kind in ('payload','root','gen','map','media','acquire','release','crcdrift'):
            h=Harness(self.raw);h.run()
            if kind=='payload':h.m.put(PAYLOAD,0)
            if kind in ('root','gen','map','media'):
                p=b.FIELDS[('root','gen','map','media').index(kind)];h.m.put(p,h.m.get(p)+1)
            if kind=='acquire':h.fail_acquire=True
            if kind=='release':h.fail_release=True
            if kind=='crcdrift':h.drift_crc=True
            result=h.run();self.assertEqual(h.native,2,kind);self.assertEqual(result['result'],b.DEST)
            self.assertEqual(result['v1'],0x56781234)
            if kind in ('acquire','release','crcdrift'):self.assertEqual(h.m.get(STATE),0)
    def test_actual_generated_crc_cold_warm(self):
        h=Harness(self.raw,real_crc=True);h.run();self.assertEqual(h.m.get(STATE),1)
        h.run();self.assertEqual(h.native,1)
    def test_transfer_corruption_never_publishes(self):
        h=Harness(bytes([self.raw[0]^1])+self.raw[1:]);r=h.run()
        self.assertEqual(r['result'],b.DEST);self.assertEqual(h.native,1);self.assertEqual(h.m.get(STATE),0)
    def test_reset_preserves_busy(self):
        h=Harness(self.raw);h.run();h.m.put(STATE+4,1);m=h.m;before=dict(m.memory);m.pc=h.asm.labels['reset'];m.next_pc=m.pc+4;m.r[29]=SP;m.r[31]=b.ISSUER
        while m.pc!=b.ISSUER:m.step()
        self.assertEqual(m.get(STATE),0);self.assertEqual(m.get(STATE+4),1)
        self.assertEqual(bytes(m.get(PAYLOAD+i,1)for i in range(b.SIZE)),self.raw)
    def test_geometry_rejects(self):
        for state,payload in [(STATE,STATE),(BASE,PAYLOAD),(STATE,BASE),(STATE,0x807ff000)]:
            with self.assertRaises(ValueError):b.generate(BASE,CRC_ENTRY,ACQUIRE,RELEASE,state=state,payload=payload)

if __name__=='__main__':unittest.main()
