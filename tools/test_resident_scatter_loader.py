# SPDX-License-Identifier: MIT
"""Focused synthetic loader control-flow checks; not BIOS/runtime execution.

Uses local native_mips.py delay model; BIOS and CRC are explicitly stubbed.
CRC function is stubbed with stdlib zlib here; its unchanged source is inherited
from the previously tested wrapper, not newly claimed hardware evidence.
"""
import unittest
from pathlib import Path
import native_mips as model
import json
import struct
import sys
import zlib
import resident_loader as l

def run_cases(aux_length=65536+4096, only_success=False, initial_irq=1):
    body=bytes((i*17+3)&255 for i in range(2048));aux=bytes((i*13+7)&255 for i in range(aux_length))
    target=l.exe(body,0x80010000,0x80010000)
    c=dict(chunks=[dict(offset=i,size=len(aux[i:i+0x8000]),crc=zlib.crc32(aux[i:i+0x8000])) for i in range(0,len(aux),0x8000)],entry=0x80010000,gp=0,load=0x80010000,size=len(body),header_crc=zlib.crc32(target[:2048]),
           body_crc=zlib.crc32(body),aux_crc=zlib.crc32(aux),aux_size=len(aux),aux_base=0x80200000,
           header_fields=[l.word(target,o) for o in range(0x10,0x38,4)],
           patches=[(0x80010040,l.word(body,0x40),0x12345678),(0x80010044,l.word(body,0x44),0x87654321)],init_entry=0x80200000)
    import resident_scatter_contract as scatter
    m=scatter.build(aux[:65536],aux[65536:],metadata_bytes=256,payload_bytes=18*2048)
    c.update(scatter_manifest=m,aux_sha256=l.sha(aux),reserved_end=0x80210000,
             metadata_ranges=[(0x80210000,0x80220000)],
             data_ranges=[(0x80220000,0x8023D000),(m['metadata'][0],m['payload'][1])],
             chunks=[dict(offset=x['file_offset'],destination=x['destination'],size=x['size'],crc=x['crc32'])for x in m['chunks']])
    g=l.generate(c);rows=g['rows'];results=[]
    for fault in (('none',) if only_success else ('none','missing_aux','short_aux','corrupt_aux','short_body','bad_header','last_preimage','two_mib','copy_corruption','second_corrupt','first_short','init_failure','corrupt_body','third_corrupt','extension_copy_corruption')):
        class ProbeMachine(model.Machine):
            def canonical(self,address):
                if 0xa0000000<=address<0xa0800000:
                    return 0x80000000+((address-0xa0000000)%(0x200000 if fault=='two_mib' else 0x800000))
                return address
            def put(self,address,value,size=4):return super().put(self.canonical(address),value,size)
            def get(self,address,size=4):return super().get(self.canonical(address),size)
        m=ProbeMachine({r['pc']:r['word'] for r in rows},l.BASE)
        opened=[]
        m.r[29]=0x801fff00;m.r[31]=0x80002000
        initial=list(m.r)
        for i,b in enumerate(g['exe'][2048:]):m.put(l.word(g['exe'],0x18)+i,b,1)
        for address in range(0x80210000,0x8023D000,4):m.put(address,0xa5a5a5a5)
        probes=[(g['labels']['probe_word']|0x20000000)+i*0x200000 for i in range(4)]
        for i,address in enumerate(probes):m.put(address,0x31415926+i)
        probe_before=[m.get(address) for address in probes]
        files={'cdrom:\\SLPS_005.50;1':target,'cdrom:\\NEWCORE.BIN;1':aux}
        if fault=='missing_aux':del files['cdrom:\\NEWCORE.BIN;1']
        if fault=='first_short':files['cdrom:\\NEWCORE.BIN;1']=aux[:32767]
        if fault=='second_corrupt':files['cdrom:\\NEWCORE.BIN;1']=aux[:32768]+b'X'+aux[32769:]
        if fault=='short_aux':files['cdrom:\\NEWCORE.BIN;1']=aux[:-1]
        if fault=='corrupt_aux':files['cdrom:\\NEWCORE.BIN;1']=b'X'+aux[1:]
        if fault=='short_body':files['cdrom:\\SLPS_005.50;1']=target[:-1]
        if fault=='bad_header':files['cdrom:\\SLPS_005.50;1']=b'X'+target[1:]
        if fault=='corrupt_body':files['cdrom:\\SLPS_005.50;1']=target[:2048]+b'X'+target[2049:]
        if fault=='third_corrupt':files['cdrom:\\NEWCORE.BIN;1']=aux[:65536]+b'X'+aux[65537:]
        fd={};nfd=3;irq=initial_irq;flush=0;setmem=0;init_calls=0;mutated=False;steps=0
        while m.pc not in (c['entry'],g['labels']['diagnostic_stop']):
            steps+=1;assert steps<400000
            if fault=='copy_corruption' and m.pc==g['labels']['copied_crc_begin'] and not mutated:
                m.put(c['aux_base'],0xbad);mutated=True
            if fault=='extension_copy_corruption' and m.pc==g['labels']['copied_extent1_crc_begin'] and not mutated:
                m.put(0x8023D000,0xbad);mutated=True
            if fault=='last_preimage' and m.pc==g['labels']['preimage_loop'] and not mutated:
                m.put(c['patches'][-1][0],0xbad);mutated=True
            if m.pc == c['init_entry']:
                assert irq==0 and flush==1
                assert not [x for x in m.writes if x[0] in {p[0] for p in c['patches']}]
                assert all(m.get(address)==0xa5a5a5a5 for address in range(0x80210000,0x8023D000,4)), 'Scatter copy must not touch old state gap'
                init_calls+=1
                # Explicit boundary stub: only declared data windows cleared;
                # production initializer integration is a separate test gate.
                for lo,hi in c['scatter_manifest']['zero_ranges']:
                    for address in range(lo,hi,4):m.put(address,0)
                assert bytes(m.get(0x80200000+i,1)for i in range(65536))==aux[:65536]
                assert bytes(m.get(0x8023D000+i,1)for i in range(aux_length-65536))==aux[65536:]
                ra=m.r[31]
                for r in [1,*range(2,16),24,25]:m.r[r]=0xcafe0000+r
                m.r[2]=0 if fault=='init_failure' else 1
                m.pc=ra;m.next_pc=ra+4
            elif m.pc in (0xa0,0xb0,g['labels']['crc32']):
                assert m.pending_load is None
                ra=m.r[31];args=m.r[4:7];result=0
                if m.pc==g['labels']['crc32']:
                    result=zlib.crc32(bytes(m.get(args[0]+i,1) for i in range(args[1])))
                elif m.pc==0xa0:
                    if m.r[9]==0x44:flush+=1
                    elif m.r[9]==0x9f:
                        assert args[0]==8;setmem+=1
                    else:raise AssertionError('Unexpected A0 selector')
                else:
                    assert irq==1
                    n=m.r[9]
                    if n==0x32:
                        name='';a=args[0]
                        while m.get(a,1):name+=chr(m.get(a,1));a+=1
                        opened.append(name);result=-1
                        if name in files:result=nfd;fd[nfd]=[name,0];nfd+=1
                    elif n==0x34:
                        assert args[1]+args[2]<=0x80200000, 'BIOS read must stay in low RAM'
                        name,pos=fd[args[0]]
                        if 'NEWCORE' in name:assert args[1]==l.STAGING and args[2]<=32768
                        chunk=files[name][pos:pos+args[2]]
                        for i,b in enumerate(chunk):m.put(args[1]+i,b,1)
                        fd[args[0]][1]+=len(chunk);result=len(chunk)
                    elif n==0x36:del fd[args[0]]
                    else:raise AssertionError('BIOS selector')
                for r in [1,*range(2,16),24,25]:m.r[r]=0xcafe0000+r
                m.r[2]=result&0xffffffff;m.r[31]=ra;m.pc=ra;m.next_pc=ra+4
            elif m.code[m.pc]==12:
                n=m.r[4]
                if n==1:m.r[2]=irq;irq=0
                elif n==2:irq=1
                else:raise AssertionError('syscall')
                m.pc=m.next_pc;m.next_pc+=4
            else:
                if m.pc==g['labels']['probe_write_first']:assert setmem==1
                m.step()
        stores=[x for x in m.writes if x[0] in {p[0] for p in c['patches']}]
        success=fault=='none'
        assert len(stores)==(len(c['patches']) if success else 0)
        assert not m.load_hazards and not fd
        assert all(m.get(x['pc'])==x['word'] for x in rows if x['pc']!=g['labels']['probe_word']), 'Header/staging cannot overwrite code/data'
        assert [m.get(address) for address in probes]==probe_before
        if fault=='two_mib':assert not any('NEWCORE' in n for n in opened)
        entered=m.pc==c['entry']
        assert entered==(fault not in ('short_body','bad_header','corrupt_body'))
        if entered:
            assert irq==initial_irq
            assert all(m.r[l.R[r]]==initial[l.R[r]] for r in l.PRESERVE+['sp'])
        assert init_calls==(1 if success or fault=='init_failure' else 0)
        if entered:assert setmem==1
        if success:assert flush==2 and all(m.get(p[0])==p[2] for p in c['patches'])
        results.append(dict(fault=fault,target_entered=entered,patch_stores=len(stores),flushes=flush,probe_words_restored=True,aux_opened=any('NEWCORE' in n for n in opened)))
    return dict(aux_length=aux_length,schema='resident-scatter-loader-focused-v1',status='PASS',cases=results,runtime_validated=False,crc_stubbed=True,bios_high_ram_reads=0)


class ScatterLoaderTests(unittest.TestCase):
    def test_three_chunk_fault_matrix(self):
        r=run_cases();self.assertEqual(len(r['cases']),15)
    def test_initial_irq_disabled(self):run_cases(initial_irq=0)
    def test_maximum_extension(self):run_cases(65536+16384,only_success=True)
    def test_legacy_exact_saved_v007_wrapper(self):
        p=Path(__file__).resolve().parents[1]/'private/candidates/map-skip-v007/BUILD.json'
        if not p.exists():self.skipTest('private accepted build manifest absent')
        b=json.loads(p.read_text());g=l.generate(b['loader_contract'])
        self.assertEqual(l.sha(g['exe']),b['artifacts']['NEWBOOT.EXE']['sha256'])
    def test_contract_actual_bytes_and_rejections(self):
        import copy
        import resident_scatter_contract as scatter
        root=Path(__file__).resolve().parents[1]
        p=root/'private/inputs/main/identity/BOOT.bin'
        if not p.exists():self.skipTest('private original absent')
        target=bytearray(p.read_bytes());target[0x22f0]=8;target=bytes(target)
        aux=bytes(65536)+bytes([17])*4096
        sm=scatter.build(aux[:65536],aux[65536:],metadata_bytes=256,payload_bytes=18*2048)
        args=(target,l.MEM8_SHA,aux,[(0x80074044,l.word(target,2048+0x74044-0x30000),0)],0x80200000,0x80210000)
        kw=dict(init_entry=0x8023D000,metadata_ranges=[(0x80210000,0x80220000)],
                data_ranges=[(0x80220000,0x8023D000),(sm['metadata'][0],sm['payload'][1])],scatter_manifest=sm)
        c=l.make_contract(*args,**kw);g=l.generate(c)
        self.assertLessEqual(g['code_data_bytes'],4096)
        self.assertEqual(len(c['chunks']),3)
        for mutation in [lambda d:d['chunks'][2].update(destination=0x80210000),
                         lambda d:d['chunks'][2].update(offset=65532),
                         lambda d:d['scatter_manifest']['code_extents'][1].update(destination=0x80220000),
                         lambda d:d['scatter_manifest']['zero_ranges'].append([0x8023D000,0x8023D004]),
                         lambda d:d.update(init_entry=0x80210000)]:
            bad=copy.deepcopy(c);mutation(bad)
            with self.assertRaises((ValueError,IndexError)):l.generate(bad)
        for badkw in [dict(kw,data_ranges=[(0x80220000,sm['payload'][1])]),
                      dict(kw,init_entry=0x80210000),dict(kw,data_ranges=[])]:
            with self.assertRaises(ValueError):l.make_contract(*args,**badkw)
        wrong=bytearray(aux);wrong[-1]^=1
        with self.assertRaises(ValueError):l.make_contract(target,l.MEM8_SHA,bytes(wrong),args[3],args[4],args[5],**kw)

if __name__=='__main__':unittest.main()
