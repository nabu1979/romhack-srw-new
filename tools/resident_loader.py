# SPDX-License-Identifier: MIT
"""Self-authored bootstrap for a manifest-bounded expanded-RAM resident.

Adapted from the self-authored SRW2/EX loader; NEW geometry is
independently read from authenticated SLPS_005.50. No gameplay hooks are
authorized by this loader alone.

Original target bytes are read and fully CRC-checked before helper I/O. Helper
failure enters the already-verified unpatched target; target failure stops.
Every target preimage is checked before any patch store. Cache flush brackets
optional resident initialization and all-or-none publication under the original
critical-state contract. No old high-RAM auxiliary placement is reused.
CRC detects ordinary corruption, not adversarial authentication. Optional init must preserve callee ABI and return1 on success; other returns
fallback before any hooks. None means stateless core. Hardware and BIOS
behavior are unverified for this integrated version.
"""
import hashlib
import re
import struct
import zlib

ORIGINAL_SHA = '72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
MEM8_SHA = '8dc72f4cc556c91dac7cd249def738f3f57334bb2e5bcf4bc22a65ba47ac5476'
WRAPPER_NAME, TARGET_NAME, HELPER_NAME = 'NEWBOOT.EXE;1', 'SLPS_005.50;1', 'NEWCORE.BIN;1'
STAGING, BASE, SCRATCH = 0x801e0000, 0x801e8000, 0x801e0000
REG='zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split()
R={r:i for i,r in enumerate(REG)}
PRESERVE=['ra','gp','a0','a1']+[f's{i}' for i in range(8)]+['fp']
FRAME=80

def need(ok, why):
    if not ok: raise ValueError(why)

def sha(b): return hashlib.sha256(b).hexdigest()
def word(b,o): return struct.unpack_from('<I',b,o)[0]

class Asm:
    def __init__(self,base): self.base=base; self.rows=[]; self.labels={}; self.fix=[]
    @property
    def pc(self): return self.base+len(self.rows)*4
    def label(self,s): need(s not in self.labels,'Duplicate label'); self.labels[s]=self.pc
    def emit(self,w,s): self.rows.append(dict(pc=self.pc,word=w,asm=s))
    def nop(self): self.emit(0,'nop')
    def i(self,op,t,s,n,name): self.emit(op<<26|R[s]<<21|R[t]<<16|(n&65535),f'{name} {t},{s},{n}')
    def rr(self,fn,d,s,t,name): self.emit(R[s]<<21|R[t]<<16|R[d]<<11|fn,f'{name} {d},{s},{t}')
    def shift(self,fn,d,t,n): self.emit(R[t]<<16|R[d]<<11|n<<6|fn,f'shift{fn} {d},{t},{n}')
    def li(self,t,n):
        if -32768<=n<=32767:self.i(9,t,'zero',n,'addiu')
        else:self.i(15,t,'zero',n>>16,'lui');self.i(13,t,t,n&65535,'ori')
    def addr(self,t,l):
        self.fix.append((len(self.rows),l,'hi'));self.i(15,t,'zero',0,'lui')
        self.fix.append((len(self.rows),l,'lo'));self.i(13,t,t,0,'ori')
    def mov(self,d,s): self.rr(33,d,s,'zero','addu')
    def add(self,d,s,n): self.i(9,d,s,n,'addiu')
    def load(self,d,o,s,width=4): self.i({1:36,4:35}[width],d,s,o,'load');self.nop()
    def sw(self,t,o,s): self.i(43,t,s,o,'sw')
    def b(self,op,s,t,l): self.fix.append((len(self.rows),l,'branch'));self.emit(op<<26|R[s]<<21|R[t]<<16,f'b{op} {s},{t},{l}');self.nop()
    def jump(self,t,link=False):
        if isinstance(t,str):self.fix.append((len(self.rows),t,'jump'));v=0
        else:need((self.pc+4)&0xf0000000==t&0xf0000000 and t%4==0,'Jump region');v=t
        self.emit((3 if link else 2)<<26|((v>>2)&0x3ffffff),f'{"jal" if link else "j"} {t}');self.nop()
    def jr(self,r): self.emit(R[r]<<21|8,'jr '+r);self.nop()
    def call(self,t): self.jump(t,True)
    def ck(self,r,n,fail): self.li('t7',n);self.b(5,r,'t7',fail)
    def negative(self,r,fail): self.shift(2,'t7',r,31);self.b(5,'t7','zero',fail)
    def sys(self,n): self.li('a0',n);self.emit(12,'syscall');self.nop()
    def data(self,label,data):
        self.label(label)
        for (w,) in struct.iter_unpack('<I',data.ljust((len(data)+3)//4*4,b'\0')):self.emit(w,'data')
    def finish(self):
        for i,l,k in self.fix:
            row=self.rows[i];v=self.labels[l]
            if k=='branch':v=(v-row['pc']-4)//4;need(-32768<=v<=32767,'Branch range')
            if k=='hi':v>>=16
            if k=='jump':v=(v>>2)&0x3ffffff
            row['word']|=v&(0x3ffffff if k=='jump' else 65535)
        return b''.join(struct.pack('<I',r['word'])for r in self.rows)

def exe(body,base,entry,stack=0x801fff00):
    need(len(body)%2048==0 and base%4==0,'EXE aligned geometry')
    h=bytearray(2048);h[:8]=b'PS-X EXE'
    struct.pack_into('<IIII',h,0x10,entry,0,base,len(body));struct.pack_into('<I',h,0x30,stack)
    return bytes(h)+body

def make_contract(target, expected_sha, aux, patches, aux_base, reserved_end, init_entry=None, metadata_ranges=(), data_ranges=(), scatter_manifest=None, target_profile=None):
    if target_profile is None:
        need(expected_sha == MEM8_SHA and sha(target)==expected_sha,'Reviewed SetMem8 NEW BOOT required for resident publication')
    else:
        from bgm_target_contract import SCHEMA as MUSIC_TARGET_SCHEMA
        if target_profile.get('schema')==MUSIC_TARGET_SCHEMA:
            from bgm_target_contract import validate as validate_target
        else:
            from window_frame_target import validate as validate_target
        validate_target(target,target_profile)
        need(expected_sha==sha(target),'Exact authenticated BGM target SHA')
    need(target[:8]==b'PS-X EXE','PS-X EXE header')
    entry,gp,load,size=struct.unpack_from('<IIII',target,0x10)
    need((entry,load,size)==(0x80031a18,0x80030000,0xe6800),'Exact original load geometry')
    need(word(target,0x30)==0x801ffff0, 'Exact NEW original stack')
    need(load+size<=STAGING, 'Target excludes bootstrap staging/code')
    need(len(target)==2048+size,'Exact target file length')
    need(word(target,0x28)==word(target,0x2c)==word(target,0x34)==0,'No loader BSS/stack-size side effects')
    if scatter_manifest is None:
        need(aux_base==0x80200000 and 0<len(aux)<=0x10000 and len(aux)%4==0 and aux_base+len(aux)==reserved_end,'DuckStation expanded-RAM core range only')
        code_ranges=[(aux_base,aux_base+len(aux))]
    else:
        if scatter_manifest.get('schema')=='new-f-style-scatter-v1':
            from f_style_scatter import validate
        elif scatter_manifest.get('schema')=='new-music-scatter-proposal-v1':
            from music_scatter_contract import validate
        else:
            from resident_scatter_contract import validate
        validate(scatter_manifest,aux)
        need(aux_base==0x80200000 and reserved_end==0x80210000,'Scatter preserves old core window')
        code_ranges=[(e['destination'],e['destination']+e['size']) for e in scatter_manifest['code_extents']]
    need(init_entry is None or init_entry%4==0 and any(lo<=init_entry<hi for lo,hi in code_ranges),'Resident init entry')
    need(init_entry is not None or not metadata_ranges, 'Stateful metadata requires explicit initialization')
    out=[]
    for address,before,new in patches:
        need(load<=address<=load+size-4 and address%4==0 and 0<=new<=0xffffffff,'Patch owner/alignment')
        need(word(target,2048+address-load)==before,'All original preimages')
        out.append((address,before,new))
    ranges=sorted(tuple(r) for r in metadata_ranges)
    for i,(start,end) in enumerate(ranges):
        need(0x80210000<=start<end<=0x80220000 and start%4==end%4==0,'Explicit bounded metadata ownership')
        need(i==0 or ranges[i-1][1]<=start,'Non-overlapping metadata ranges')
    data=sorted(tuple(r) for r in data_ranges)
    need(init_entry is not None or not data, 'Resident data requires explicit initialization')
    for i,(start,end) in enumerate(data):
        need(0x80220000<=start<end<=0x80800000 and start%4==end%4==0, 'Explicit bounded data ownership')
        need(i==0 or data[i-1][1]<=start, 'Non-overlapping data ranges')
    need(1<=len(out)<=40 and len(set(p[0]for p in out))==len(out),'Bounded unique patch set')
    chunks=[dict(offset=i,size=len(aux[i:i+0x8000]),crc=zlib.crc32(aux[i:i+0x8000])) for i in range(0,len(aux),0x8000)]
    if scatter_manifest is not None:
        need(init_entry is not None,'Scatter requires explicit initializer')
        for lo,hi in ranges+data:
            need(all(hi<=clo or chi<=lo for clo,chi in code_ranges),'Scatter code cannot alias metadata/data')
        need(all(any(lo<=a and b<=hi for lo,hi in data) for a,b in
                 [scatter_manifest['metadata'],scatter_manifest['payload']]),'New scatter data explicitly owned')
        chunks=[dict(offset=x['file_offset'],destination=x['destination'],size=x['size'],crc=x['crc32'])
                for x in scatter_manifest['chunks']]
    contract = dict(chunks=chunks,entry=entry,gp=gp,load=load,size=size,header_crc=zlib.crc32(target[:2048]),
        body_crc=zlib.crc32(target[2048:]),aux_crc=zlib.crc32(aux),target_sha256=sha(target),aux_sha256=sha(aux),aux_size=len(aux),aux_base=aux_base,reserved_end=reserved_end,
        header_fields=[word(target,o)for o in range(0x10,0x38,4)],patches=out,init_entry=init_entry,metadata_ranges=ranges,
        ownership=dict(staging=[STAGING,BASE],wrapper=[BASE,BASE+4096],core=[aux_base,reserved_end],
                       core_window=[0x80200000,0x80210000],metadata_window=[0x80210000,0x80220000],
                       metadata=ranges,target=[load,load+size]))

    # Descriptive ownership only: resident init owns initialization and validity.
    # Empty ranges preserve the established contract and wrapper byte-for-byte.
    if data:
        contract['data_ranges']=data
        contract['ownership']['data']=data
        contract['ownership']['data_window']=[0x80220000,0x80800000]
    if scatter_manifest is not None:
        import copy
        contract['scatter_manifest']=copy.deepcopy(scatter_manifest)
        contract['ownership']['code_extents']=code_ranges
    if target_profile is not None:
        import copy
        contract['target_profile']=copy.deepcopy(target_profile)
    return contract

def _scatter_check(c):
    if c['scatter_manifest'].get('schema')=='new-f-style-scatter-v1':
        from f_style_scatter import validate_loader
        return validate_loader(c)
    if c['scatter_manifest'].get('schema')=='new-music-scatter-proposal-v1':
        if 'early_confirmation_profile' in c:
            from early_input_extension import validate_loader
            return validate_loader(c)
        from music_cache_extension import validate_loader
        return validate_loader(c)
    # Runtime generator has hashes, not file bytes. Recheck geometry and all
    # duplicated CRC/size/offset fields; make_contract validated actual bytes.
    from resident_scatter_contract import BASE,CORE_SIZE,EXT_BASE,EXT_MAX,OLD_ZERO,NEW_DATA_MAX
    m=c['scatter_manifest'];e=m['code_extents']
    need(m.get('schema')=='new-resident-scatter-proposal-v1' and m.get('production_supported') is False and
         m.get('executable_loader') is False,'Exact bounded scatter manifest schema')
    need(len(e)==2 and (e[0]['file_offset'],e[0]['destination'],e[0]['size'])==(0,BASE,CORE_SIZE),'Legacy scatter extent')
    need((e[1]['file_offset'],e[1]['destination'])==(CORE_SIZE,EXT_BASE) and
         0<e[1]['size']<=EXT_MAX and e[1]['size']%4==0,'Extension scatter extent')
    need(c['aux_base']==BASE and c['reserved_end']==BASE+CORE_SIZE and
         c['aux_size']==m['file_size']==CORE_SIZE+e[1]['size'] and
         c['aux_sha256']==m['file_sha256'],'Scatter file identity/size')
    need(m['old_zero']==list(OLD_ZERO),'Old zero range preserved')
    md,pd=m['metadata'],m['payload']
    need(len(md)==len(pd)==2 and all(isinstance(x,int) and x%4==0 for x in md+pd) and
         md[0]==EXT_BASE+e[1]['size'] and md[0]<md[1]==pd[0]<pd[1] and
         pd[1]-md[0]<=NEW_DATA_MAX,'New data geometry')
    need(m['zero_ranges']==[list(OLD_ZERO),md,pd],'Explicit zero excludes code')
    need(c['init_entry'] is not None and c['init_entry']%4==0 and
         any(x['destination']<=c['init_entry']<x['destination']+x['size'] for x in e),'Scatter initializer')
    expected=[];n=0
    for extent in e:
        need(0<=extent['crc32']<=0xffffffff,'Extent CRC')
        for local in range(0,extent['size'],0x8000):
            x=m['chunks'][n];size=min(0x8000,extent['size']-local)
            need((x['file_offset'],x['destination'],x['size'])==
                 (extent['file_offset']+local,extent['destination']+local,size),'Exact chunk geometry')
            expected.append(dict(offset=x['file_offset'],destination=x['destination'],size=size,crc=x['crc32']));n+=1
    need(n==len(m['chunks'])==3 and c['chunks']==expected,'Exactly three scatter chunks')
    need(e[1]['crc32']==expected[2]['crc'],'Extension whole/chunk CRC identity')
    for lo,hi in c.get('metadata_ranges',[])+c.get('data_ranges',[]):
        need(all(hi<=x['destination'] or x['destination']+x['size']<=lo for x in e),'Data/code aliases')
    need(all(any(lo<=a and b<=hi for lo,hi in c.get('data_ranges',[])) for a,b in (md,pd)),'New data ownership')
    return e

def generate(c, target_name=TARGET_NAME, guard_mode='full'):
    need(guard_mode == 'full', 'Full original-body CRC required')
    need(isinstance(target_name,str) and re.fullmatch(r'[A-Z0-9_]{1,8}\.[A-Z0-9_]{1,3};1',target_name) is not None, 'Target name must be uppercase ASCII root ISO8.3 with version ;1, without a path')
    need(target_name == TARGET_NAME, 'Exact independently identified NEW target name')
    if 'target_profile' in c:
        from bgm_target_contract import SCHEMA
        from window_frame_target import SCHEMA as WINDOW_SCHEMA
        need(c['target_profile'].get('schema') in (SCHEMA,WINDOW_SCHEMA) and c['target_profile'].get('target_sha256')==c['target_sha256'],'Target profile identity binding')
    extents=_scatter_check(c) if 'scatter_manifest' in c else None
    chunks=c['chunks']
    f_style=c.get('scatter_manifest',{}).get('schema')=='new-f-style-scatter-v1'
    need(1<=len(chunks)<=(7 if f_style else 3 if extents else 2) and sum(x['size'] for x in chunks)==c['aux_size'],'Bounded chunk total')
    offset=0
    for x in chunks:
        need(x['offset']==offset and 0<x['size']<=0x8000 and x['size']%4==0 and 0<=x['crc']<=0xffffffff,'Contiguous aligned chunk')
        offset+=x['size']
    need(c['aux_base']==0x80200000 and offset<=(0x34000 if f_style else 0x14000 if extents else 0x10000),'Core file bound')
    a=Asm(BASE);a.label('entry');a.add('sp','sp',-FRAME)
    for i,r in enumerate(PRESERVE):a.sw(r,16+4*i,'sp')
    # Existing BIOS syscall API. Remember canonical entry critical-state.
    a.sys(1);a.sw('v0',68,'sp');a.sys(2)
    a.addr('a0','target_name');a.li('a1',1);a.call('open');a.mov('s0','v0');a.negative('v0','target_stop')
    a.mov('a0','s0');a.li('a1',SCRATCH);a.li('a2',2048);a.call('read');a.ck('v0',2048,'target_close_stop')
    a.label('header_validate');a.li('s1',SCRATCH+0x10);a.addr('s2','header_fields');a.li('s3',10)
    a.label('field_loop');a.load('t0',0,'s1');a.load('t1',0,'s2');a.b(5,'t0','t1','target_close_stop')
    a.add('s1','s1',4);a.add('s2','s2',4);a.add('s3','s3',-1);a.b(5,'s3','zero','field_loop')
    a.label('header_crc_begin');a.li('a0',SCRATCH);a.li('a1',2048);a.call('crc32');a.label('header_crc_end');a.ck('v0',c['header_crc'],'target_close_stop')
    a.label('target_body_read');a.mov('a0','s0');a.li('a1',c['load']);a.li('a2',c['size']);a.call('read');a.mov('s1','v0')
    a.mov('a0','s0');a.call('close');a.negative('v0','target_stop');a.ck('s1',c['size'],'target_stop')
    if guard_mode=='full':
        a.label('body_crc_begin');a.li('a0',c['load']);a.li('a1',c['size']);a.call('crc32');a.label('body_crc_end');a.ck('v0',c['body_crc'],'target_stop')
    if guard_mode=='reduced':
        # Target instructions must be admitted independently of helper I/O.
        a.label('target_preimage_begin');a.sys(1);a.addr('s1','patches');a.li('s2',len(c['patches']))
        a.label('target_preimage_loop');a.load('t0',0,'s1');a.load('t1',4,'s1');a.load('t2',0,'t0');a.b(5,'t1','t2','target_stop')
        a.add('s1','s1',12);a.add('s2','s2',-1);a.b(5,'s2','zero','target_preimage_loop')
        a.label('target_preimage_verified');a.sys(2)
    a.label('target_valid')
    # BIOS A0/9F: explicitly enable 8MiB before probing; original boot selected2MiB.
    # A successful call is NOT proof: the following reversible alias probe gates helper I/O.
    a.label('setmem8_begin');a.li('a0',8);a.call('setmem');a.label('setmem8_done')
    # Probe a word explicitly owned by this wrapper at four 2MiB bank offsets.
    # BIOS loading has completed and no resident I/O is active. IRQ exclusion is
    # not a DMA-stop claim. DuckStation documented 2MiB/8MiB modes only.
    a.sys(1);a.addr('t0','probe_word');a.li('t1',0x20000000);a.rr(37,'t0','t0','t1','or')
    a.li('t7',0x200000)
    for dst,src in [('t1','t0'),('t2','t1'),('t3','t2')]:a.rr(33,dst,src,'t7','addu')
    for saved,address in zip(['s4','s5','s6','s7'],['t0','t1','t2','t3']):a.load(saved,0,address)
    for register,value in zip(['t4','t5','t6','t7'],[0x13579bdf,0x2468ace0,0x5aa55aa5,0xa55aa55a]):a.li(register,value)
    a.label('probe_write_first')
    for value,address in zip(['t4','t5','t6','t7'],['t0','t1','t2','t3']):a.sw(value,0,address)
    for value,address in zip(['t4','t5','t6','t7'],['t0','t1','t2','t3']):a.load('v0',0,address);a.b(5,'v0',value,'probe_fail')
    for value,address in zip(['t7','t6','t5','t4'],['t0','t1','t2','t3']):a.sw(value,0,address)
    for value,address in zip(['t7','t6','t5','t4'],['t0','t1','t2','t3']):a.load('v0',0,address);a.b(5,'v0',value,'probe_fail')
    a.label('probe_restore_success')
    for saved,address in zip(['s7','s6','s5','s4'],['t3','t2','t1','t0']):a.sw(saved,0,address)
    a.sys(2);a.jump('capability_verified')
    a.label('probe_fail')
    for saved,address in zip(['s7','s6','s5','s4'],['t3','t2','t1','t0']):a.sw(saved,0,address)
    a.jump('fallback')
    a.label('capability_verified');a.addr('a0','aux_name');a.li('a1',1);a.call('open');a.mov('s0','v0');a.negative('v0','fallback')
    for index,x in enumerate(chunks):
        a.mov('a0','s0');a.li('a1',STAGING);a.li('a2',x['size']);a.call('read')
        a.ck('v0',x['size'],'aux_close_fallback')
        a.label(f'chunk{index}_crc_begin');a.li('a0',STAGING);a.li('a1',x['size']);a.call('crc32')
        a.label(f'chunk{index}_crc_end');a.ck('v0',x['crc'],'aux_close_fallback')
        a.sys(1);a.li('s1',STAGING);a.li('s2',x['destination'] if extents else c['aux_base']+x['offset']);a.li('s3',x['size']//4)
        a.label(f'copy_loop{index}');a.load('t0',0,'s1');a.sw('t0',0,'s2')
        a.add('s1','s1',4);a.add('s2','s2',4);a.add('s3','s3',-1);a.b(5,'s3','zero',f'copy_loop{index}')
        a.sys(2)
    a.mov('a0','s0');a.call('close');a.negative('v0','fallback');a.sys(1)
    if extents:
        a.label('copied_crc_begin')
        for index,extent in enumerate(extents):
            a.label(f'copied_extent{index}_crc_begin');a.li('a0',extent['destination']);a.li('a1',extent['size']);a.call('crc32')
            a.label(f'copied_extent{index}_crc_end');a.ck('v0',extent['crc32'],'fallback')
        a.label('copied_crc_end')
    else:
        a.label('copied_crc_begin');a.li('a0',c['aux_base']);a.li('a1',c['aux_size']);a.call('crc32');a.label('copied_crc_end');a.ck('v0',c['aux_crc'],'fallback')
    # No consumer may run until every preimage passed and state is initialized.
    a.sys(1);a.addr('s1','patches');a.li('s2',len(c['patches']))
    a.label('preimage_loop');a.load('t0',0,'s1');a.load('t1',4,'s1');a.load('t2',0,'t0');a.b(5,'t1','t2','target_stop' if guard_mode=='reduced' else 'handoff')
    a.add('s1','s1',12);a.add('s2','s2',-1);a.b(5,'s2','zero','preimage_loop')
    # Core code arrived via staging and CPU copy: flush BEFORE first execution.
    a.label('preimage_verified');a.label('pre_init_flush');a.call('flush');a.label('state_init')
    if c['init_entry'] is not None:
        a.call(c['init_entry']);a.ck('v0',1,'fallback')
    a.label('state_init_done')
    a.addr('s1','patches');a.li('s2',len(c['patches']));a.label('publish')
    a.load('t0',0,'s1');a.load('t1',8,'s1');a.sw('t1',0,'t0');a.add('s1','s1',12);a.add('s2','s2',-1);a.b(5,'s2','zero','publish')
    a.label('publication_done');a.jump('handoff');a.label('fallback');a.sys(1)
    a.label('handoff');a.call('flush');a.load('t0',68,'sp');a.b(4,'t0','zero','restore');a.sys(2)
    a.label('restore')
    for i,r in enumerate(PRESERVE):a.load(r,16+4*i,'sp')
    a.add('sp','sp',FRAME);a.label('handoff_jump');a.jump(c['entry'])
    a.label('aux_close_fallback');a.mov('a0','s0');a.call('close');a.jump('fallback')
    a.label('target_close_stop');a.mov('a0','s0');a.call('close')
    a.label('target_stop');a.sys(1);a.label('diagnostic_stop');a.jump('diagnostic_stop')
    for name,selector in [('open',0x32),('read',0x34),('close',0x36)]:
        a.label(name);a.li('t2',0xb0);a.jr('t2')
        # Replace harmless jr delay with required BIOS selector.
        a.rows[-1]['word']=9<<26|R['t1']<<16|selector;a.rows[-1]['asm']=f'addiu t1,zero,{selector}'
    a.label('setmem');a.li('t2',0xa0);a.jr('t2');a.rows[-1]['word']=9<<26|R['t1']<<16|0x9f;a.rows[-1]['asm']='addiu t1,zero,159'
    a.label('flush');a.li('t2',0xa0);a.jr('t2');a.rows[-1]['word']=9<<26|R['t1']<<16|0x44;a.rows[-1]['asm']='addiu t1,zero,68'
    # Reflected CRC32: two nibble-table updates per byte, same init/final XOR.
    table=[]
    for n in range(16):
        v=n
        for _ in range(4):v=(v>>1)^(0xedb88320 if v&1 else 0)
        table.append(v)
    a.label('crc32');a.li('v0',-1);a.addr('t4','crc_table')
    a.b(4,'a1','zero','crc_done');a.label('crc_byte')
    a.load('t0',0,'a0',1);a.rr(38,'v0','v0','t0','xor')
    for _ in range(2):
        a.i(12,'t2','v0',15,'andi');a.shift(0,'t2','t2',2)
        a.rr(33,'t2','t4','t2','addu');a.load('t2',0,'t2')
        a.shift(2,'v0','v0',4);a.rr(38,'v0','v0','t2','xor')
    a.add('a0','a0',1);a.add('a1','a1',-1);a.b(5,'a1','zero','crc_byte')
    a.label('crc_done');a.li('t0',-1);a.rr(38,'v0','v0','t0','xor');a.jr('ra')
    a.data('crc_table',struct.pack('<16I',*table))
    a.label('code_end');a.data('target_name',b'cdrom:\\'+target_name.encode('ascii')+b'\0');a.data('aux_name',b'cdrom:\\'+HELPER_NAME.encode('ascii')+b'\0')
    a.data('header_fields',struct.pack('<10I',*c['header_fields']));a.data('patches',b''.join(struct.pack('<III',*p)for p in c['patches']));a.data('probe_word',bytes(4))
    body=a.finish();need(len(body)<=4096,f'Wrapper code/data exceeds owned 4096B: {len(body)}')
    if guard_mode=='reduced':a.labels['publication_store']=a.labels['publish']+16
    stages={name:dict(begin=a.labels[name+'_crc_begin'],end=a.labels[name+'_crc_end'],bytes=size,crc_function_instructions=21*size+9)for name,size in [('header',2048),('body',c['size']),*[(f'chunk{i}',x['size']) for i,x in enumerate(chunks)],*([(f'copied_extent{i}',x['size']) for i,x in enumerate(extents)] if extents else [('copied',c['aux_size'])])] if name!='body' or guard_mode=='full'}
    return dict(exe=exe(bytes(BASE-STAGING)+body.ljust(4096,b'\0'),STAGING,BASE,stack=c['header_fields'][8]),rows=a.rows,labels=a.labels,contract=c,code_data_bytes=len(body),frame=FRAME,stages=stages,target_name=target_name,guard_mode=guard_mode,runtime_body_crc=guard_mode=='full',wrapper_name=WRAPPER_NAME,helper_name=HELPER_NAME)

