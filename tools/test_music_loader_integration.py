# SPDX-License-Identifier: MIT
"""Focused synthetic loader control-flow checks; not BIOS/runtime execution.

Uses local native_mips.py delay model; BIOS services are explicit stubs.
CD reads reject nonsector size/offset with -1, matching documented CD contract.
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

def run_cases(aux_length=65536+4096, only_success=False, initial_irq=1, candidate_dir=None, historical_layout=None, native_crc=False):
    root=Path(candidate_dir) if candidate_dir is not None else Path(__file__).resolve().parents[1]/'private/candidates/integrated-v010-20261027'
    target=(root/'SLPS_005.50').read_bytes();aux=(root/'NEWCORE.BIN').read_bytes()
    c=json.loads((root/'contract.json').read_text()) if (root/'contract.json').exists() else json.loads((root/'BUILD.json').read_text())['loader_contract'];aux_length=len(aux)
    saved=(root/'NEWBOOT.EXE').read_bytes()
    if historical_layout is None:
        g=l.generate(c);assert g['exe']==saved
    else:
        import hashlib
        g=json.loads(Path(historical_layout).read_text());assert hashlib.sha256(saved).hexdigest()==g['wrapper_sha256'];g['exe']=saved
        for row in g['rows']:assert struct.unpack_from('<I',saved,2048+row['pc']-l.word(saved,0x18))[0]==row['word']
    rows=g['rows'];results=[]
    sector_aligned=all(x['size']%2048==x['offset']%2048==0 for x in c['chunks'])
    for fault in (('none',) if only_success else ('none','missing_aux','short_aux','corrupt_aux','short_body','bad_header','last_preimage','two_mib','copy_corruption','second_corrupt','first_short','init_failure','corrupt_body','third_corrupt','extension_copy_corruption')):
        class ProbeMachine(model.Machine):
            def canonical(self,address):
                if 0xa0000000<=address<0xa0800000:
                    return 0x80000000+((address-0xa0000000)%(0x200000 if fault=='two_mib' else 0x800000))
                return address
            def put(self,address,value,size=4):return super().put(self.canonical(address),value,size)
            def get(self,address,size=4):return super().get(self.canonical(address),size)
        code={r['pc']:r['word'] for r in rows}
        for ex in c.get('scatter_manifest',{}).get('code_extents',[dict(file_offset=0,size=len(aux),destination=c['aux_base'])]):
            code.update(model.words(aux[ex['file_offset']:ex['file_offset']+ex['size']],ex['destination']))
        m=ProbeMachine(code,l.BASE)
        from verify_lzb_native import Trace
        m.executed=Trace()
        read_requests=[]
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
            steps+=1;assert steps<(30000000 if native_crc else 2000000)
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
                # Actual candidate initializer runs; only injected failure is
                # a separate negative boundary, not a successful init claim.
                if fault=='init_failure':
                    ra=m.r[31];m.r[2]=0;m.pc=ra;m.next_pc=ra+4
                else:m.step()
            elif m.pc in (0xa0,0xb0) or (not native_crc and m.pc==g['labels']['crc32']):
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
                        rejected=bool((args[2]&2047) or (pos&2047) or pos>=len(files[name]))
                        chunk=b'' if rejected else files[name][pos:pos+args[2]]
                        for i,b in enumerate(chunk):m.put(args[1]+i,b,1)
                        fd[args[0]][1]+=len(chunk);result=-1 if rejected else len(chunk)
                        read_requests.append(dict(file=name.split('\\')[-1],offset=pos,requested=args[2],returned=result,rejected_unaligned=bool((args[2]&2047)or(pos&2047))))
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
        assert not any(0x80300000<=p<0x80800000 for p,n,v in m.writes if p not in {x&0x9fffffff for x in probes}), 'No payload initialization/copy before publication'
        stores=[x for x in m.writes if x[0] in {p[0] for p in c['patches']}]
        success=fault=='none' and sector_aligned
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
        assert init_calls==(1 if success or (fault=='init_failure' and sector_aligned) else 0)
        if entered:assert setmem==1
        if success:assert flush==2 and all(m.get(p[0])==p[2] for p in c['patches'])
        results.append(dict(fault=fault,target_entered=entered,patch_stores=len(stores),flushes=flush,probe_words_restored=True,aux_opened=any('NEWCORE' in n for n in opened),read_requests=read_requests,init_calls=init_calls,all_hooks_published=success))
    return dict(aux_length=aux_length,schema='music-loader-sector-reject-actual-init-v2',status='PASS',cases=results,runtime_validated=False,crc_stubbed=not native_crc,bios_high_ram_reads=0,sector_aligned=sector_aligned)

class MusicLoaderTests(unittest.TestCase):
 def test_actual_candidate_loader_faults_and_cold_init(self):
  root=Path(__file__).resolve().parents[1]/'private/candidates/integrated-v010-20261027'
  if not (root/'contract.json').exists():self.skipTest('sector-fixed candidate absent')
  r=run_cases(candidate_dir=root);self.assertEqual(len(r['cases']),15);self.assertTrue(r['sector_aligned']);self.assertTrue(r['cases'][0]['all_hooks_published'])
 def test_saved_v009_rejected_vs_v007_published(self):
  root=Path(__file__).resolve().parents[1]
  for version,directory,count in [('V007','map-skip-v007',13),('V009','music-integration-20261027',0)]:
   folder=root/'private/candidates'/directory;layout=root/f'private/research/battle/{version}_SAVED_WRAPPER_LAYOUT.json'
   if not layout.exists()or not folder.exists():self.skipTest('historical exact wrapper metadata absent')
   r=run_cases(candidate_dir=folder,historical_layout=layout,only_success=True);case=r['cases'][0]
   self.assertEqual(case['patch_stores'],count);self.assertTrue(case['target_entered'])
   if version=='V009':
    self.assertEqual(case['init_calls'],0);self.assertEqual(case['read_requests'][-1]['requested'],8864);self.assertEqual(case['read_requests'][-1]['returned'],-1)
if __name__=='__main__':unittest.main()
