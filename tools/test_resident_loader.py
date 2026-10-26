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

def run_cases(aux_length=65536, only_success=False, initial_irq=1):
    body=bytes((i*17+3)&255 for i in range(2048));aux=bytes((i*13+7)&255 for i in range(aux_length))
    target=l.exe(body,0x80010000,0x80010000)
    c=dict(chunks=[dict(offset=i,size=len(aux[i:i+0x8000]),crc=zlib.crc32(aux[i:i+0x8000])) for i in range(0,len(aux),0x8000)],entry=0x80010000,gp=0,load=0x80010000,size=len(body),header_crc=zlib.crc32(target[:2048]),
           body_crc=zlib.crc32(body),aux_crc=zlib.crc32(aux),aux_size=len(aux),aux_base=0x80200000,
           header_fields=[l.word(target,o) for o in range(0x10,0x38,4)],
           patches=[(0x80010040,l.word(body,0x40),0x12345678),(0x80010044,l.word(body,0x44),0x87654321)],init_entry=0x80200000)
    g=l.generate(c);rows=g['rows'];results=[]
    for fault in (('none',) if only_success else ('none','missing_aux','short_aux','corrupt_aux','short_body','bad_header','last_preimage','two_mib','copy_corruption','second_corrupt','first_short','init_failure','corrupt_body')):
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
        fd={};nfd=3;irq=initial_irq;flush=0;setmem=0;init_calls=0;mutated=False;steps=0
        while m.pc not in (c['entry'],g['labels']['diagnostic_stop']):
            steps+=1;assert steps<400000
            if fault=='copy_corruption' and m.pc==g['labels']['copied_crc_begin'] and not mutated:
                m.put(c['aux_base'],0xbad);mutated=True
            if fault=='last_preimage' and m.pc==g['labels']['preimage_loop'] and not mutated:
                m.put(c['patches'][-1][0],0xbad);mutated=True
            if m.pc == c['init_entry']:
                assert irq==0 and flush==1
                assert not [x for x in m.writes if x[0] in {p[0] for p in c['patches']}]
                init_calls+=1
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
    return dict(aux_length=aux_length,schema='resident-chunk-loader-focused-v1',status='PASS',cases=results,runtime_validated=False,crc_stubbed=True,bios_high_ram_reads=0)

class ResidentLoaderTests(unittest.TestCase):
    def test_fault_matrix(self):
        result=run_cases()
        self.assertEqual(len(result['cases']),13)
        self.assertEqual(result['status'],'PASS')

    def test_disabled_critical_entry_restored(self):
        self.assertEqual(run_cases(initial_irq=0)['status'],'PASS')

    def test_chunk_boundaries(self):
        for size in (32768,32772):
            self.assertEqual(run_cases(size,True)['status'],'PASS')

    def test_emitted_crc_matches_independent_zlib(self):
        target=l.exe(bytes(2048),0x80010000,0x80010000)
        c=dict(chunks=[dict(offset=0,size=4,crc=0)],aux_size=4,aux_base=0x80200000,
               load=0x80010000,size=2048,header_crc=0,body_crc=0,aux_crc=0,
               header_fields=[l.word(target,o)for o in range(0x10,0x38,4)],
               patches=[(0x80010000,0,0)],entry=0x80010000,init_entry=None)
        g=l.generate(c)
        for length in (0,1,2,15,16,256,257,2048):
            data=bytes((i*73+31)&255 for i in range(length))
            m=model.Machine({r['pc']:r['word']for r in g['rows']},g['labels']['crc32'])
            for r in g['rows']:m.put(r['pc'],r['word'])
            for i,b in enumerate(data):m.put(0x80020000+i,b,1)
            m.r[4]=0x80020000;m.r[5]=length;m.r[31]=0x80001000
            steps=0
            while m.pc!=0x80001000:
                m.step();steps+=1
                self.assertLess(steps,100000)
            self.assertEqual(m.r[2],zlib.crc32(data))
            self.assertFalse(m.load_hazards)

    def test_unknown_target_rejected(self):
        with self.assertRaises(ValueError):
            l.make_contract(b'unknown',l.MEM8_SHA,bytes(4),[],0x80200000,0x80200004)

    def test_original_target_rejected_for_resident(self):
        with self.assertRaises(ValueError):
            l.make_contract(b'unknown',l.ORIGINAL_SHA,bytes(4),[],0x80200000,0x80200004)

    def test_real_mem8_contract_geometry(self):
        root=Path(__file__).resolve().parent.parent
        source=root/'private/inputs/main/identity/BOOT.bin'
        if not source.is_file():self.skipTest('private original unavailable')
        target=bytearray(source.read_bytes())
        self.assertEqual(l.sha(target),l.ORIGINAL_SHA)
        target[0x22F0]=8
        self.assertEqual(l.sha(target),l.MEM8_SHA)
        before=l.word(target,0x800+0x80074044-0x80030000)
        args=(bytes(target),l.MEM8_SHA,bytes(4),[(0x80074044,before,before)],0x80200000,0x80200004)
        c=l.make_contract(*args,init_entry=0x80200000,metadata_ranges=[(0x80210000,0x80210100)])
        # Baselines captured before optional data ownership was introduced.
        self.assertEqual(l.sha(json.dumps(c,sort_keys=True,separators=(',',':')).encode()),
                         '2856af15602cf494faafbc6eba6c208fb37bcbf6400d4e1e350527d9d86ec3a4')
        self.assertEqual(l.sha(l.generate(c)['exe']),
                         '87f1ef589ba488357eada1435d7ac156c2f727d56a89a72f9288b740654d36aa')
        empty=l.make_contract(*args,init_entry=0x80200000,
                              metadata_ranges=[(0x80210000,0x80210100)],data_ranges=())
        self.assertEqual(c,empty)
        self.assertNotIn('data_ranges',empty)
        populated=l.make_contract(*args,init_entry=0x80200000,
                                  metadata_ranges=[(0x80210000,0x80210100)],
                                  data_ranges=[(0x80220000,0x80280000)])
        self.assertEqual(populated['data_ranges'],[(0x80220000,0x80280000)])
        self.assertEqual(populated['ownership']['data'],populated['data_ranges'])
        self.assertEqual(populated['ownership']['data_window'],[0x80220000,0x80800000])
        self.assertEqual(l.generate(populated)['exe'],l.generate(c)['exe'])
        for invalid in ([(0x80210000,0x80220000)],[(0x80220000,0x80800004)],
                        [(0x80220001,0x80280000)],[(0x80220000,0x80280002)],
                        [(0x80220000,0x80220000)],[(0x80280000,0x80220000)],
                        [(0x80220000,0x80280000),(0x80270000,0x80290000)]):
            with self.subTest(data_ranges=invalid),self.assertRaises(ValueError):
                l.make_contract(*args,init_entry=0x80200000,data_ranges=invalid)
        with self.assertRaises(ValueError):
            l.make_contract(*args,data_ranges=[(0x80220000,0x80280000)])
        adjacent=l.make_contract(*args,init_entry=0x80200000,
                                 data_ranges=[(0x80280000,0x80800000),(0x80220000,0x80280000)])
        self.assertEqual(adjacent['data_ranges'],[(0x80220000,0x80280000),(0x80280000,0x80800000)])
        self.assertEqual((c['entry'],c['load'],c['size']),(0x80031A18,0x80030000,0xE6800))
        self.assertEqual(c['header_fields'][8],0x801FFFF0)
        g=l.generate(c)
        self.assertEqual(g['target_name'],'SLPS_005.50;1')
        self.assertEqual(g['helper_name'],'NEWCORE.BIN;1')
        self.assertLessEqual(g['code_data_bytes'],4096)
        self.assertLess(g['labels']['setmem8_begin'],g['labels']['probe_write_first'])
        with self.assertRaises(ValueError):l.make_contract(*args,init_entry=0x80200000,metadata_ranges=[(0x8020FFF0,0x80210100)])
        with self.assertRaises(ValueError):l.make_contract(*args,init_entry=0x80200000,metadata_ranges=[(0x80210000,0x80210100),(0x802100FC,0x80210200)])
        with self.assertRaises(ValueError):l.generate(c,target_name='OTHER.EXE;1')
        with self.assertRaises(ValueError):l.generate(c,guard_mode='reduced')
        for patches in ([],[(0x80074044,before^1,before)],[(0x80074045,before,before)],
                        [(0x80074044,before,before)]*2,[(l.STAGING,0,0)]):
            with self.assertRaises(ValueError):
                l.make_contract(bytes(target),l.MEM8_SHA,bytes(4),patches,0x80200000,0x80200004)
        with self.assertRaises(ValueError):
            l.make_contract(*args,init_entry=0x80210000)
        with self.assertRaises(ValueError):
            l.make_contract(bytes(target),l.MEM8_SHA,bytes(65540),args[3],0x80200000,0x80210004)

if __name__=='__main__':
    unittest.main()
