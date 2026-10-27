# SPDX-License-Identifier: MIT
"""Source-generated full-skip candidate; NOT hardware/gameplay accepted."""
import struct,hashlib,zlib
import skip_component_layout as layout
import skip_single_press_v2 as old
import mapped_final_prompt_adapter as adapter
import map_postdecode_hook as post
import skip_frame_service as frame_service
import voltes_scene2_cut as voltes
from resident_loader import Asm,need,sha,ORIGINAL_SHA,MEM8_SHA,make_contract
MAP_SHA='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'

def generate():
    core,scripts,m=layout.generate(); base=m['code_used_through']; a=Asm(base)
    saved=['s'+str(i) for i in range(8)]+['gp','fp','ra']
    a.label('init');a.add('sp','sp',-48)
    for i,r in enumerate(saved):a.sw(r,4*i,'sp')
    a.li('t0',layout.CODE_END);a.li('t1',layout.END)
    a.label('zero');a.sw('zero',0,'t0');a.add('t0','t0',4);a.b(5,'t0','t1','zero')
    a.addr('t0','scripts');a.li('t1',layout.ADDR['scripts']);a.li('t2',len(scripts))
    a.label('copy');a.load('t3',0,'t0',1);a.i(40,'t3','t1',0,'sb');a.add('t0','t0',1);a.add('t1','t1',1);a.add('t2','t2',-1);a.b(5,'t2','zero','copy')
    calls=[m['components'][name]['labels']['init'] for name in ('old_anchored_core','mapped_adapter','postdecode','event_sequence')]
    for entry in calls:a.call(entry);a.li('t0',1);a.b(5,'v0','t0','failed')
    a.li('v0',1);a.jump('done');a.label('failed');a.li('v0',0)
    a.label('done')
    for i,r in enumerate(saved):a.load(r,4*i,'sp')
    a.add('sp','sp',48);a.jr('ra');a.data('scripts',scripts.ljust((len(scripts)+3)&~3,b'\0'))
    blob=a.finish();need(base+len(blob)<=layout.CODE_END,'Cold initializer exceeds core')
    out=bytearray(core);out[base-layout.CODE:base-layout.CODE+len(blob)]=blob
    m.update(status='UNVERIFIED_HARDWARE_CANDIDATE',installable=False,init_entry=a.labels['init'],init_calls=calls,
      init_bytes=len(blob),code_used_through=base+len(blob),code_free_tail=layout.CODE_END-base-len(blob),
      code_sha256=sha(out),code_crc32=f'{zlib.crc32(out)&0xffffffff:08x}',
      unlinked=['actual GPU/gameplay acceptance; no media publication authorized by this generator'])
    m['spans'].append(dict(name='code:cold_init_and_selfauthored_scripts',start=base,end=base+len(blob)))
    layout.validate_spans(m['spans'])
    return bytes(out),m

def contract(original,target,map_bytes):
    need(sha(original)==ORIGINAL_SHA,'Exact original BOOT required')
    need(sha(target)==MEM8_SHA,'Exact MEM8 target required')
    need(sha(map_bytes)==MAP_SHA,'Exact original decoded MAP required')
    core,m=generate();c=m['components'];patches=[]
    sites=[(old.HOOKS['branch'],c['display_gate']['base'])]
    sites += [(old.HOOKS[n],c['postcommit_dispatch']['labels'][n]) for n in ('dispatch','root','restore')]
    sites += [(adapter.HOOKS['counter'],c['mapped_adapter']['labels']['counter'])]
    for (address,pre),entry in sites:
        need(struct.unpack_from('<II',original,2048+address-0x80030000)==pre,'Hook preimage')
        patches.extend(((address,pre[0],0x08000000|((entry>>2)&0x3ffffff)),(address+4,pre[1],0)))
    need(struct.unpack_from('<II',original,2048+post.CALLSITE-0x80030000)==(post.PREIMAGE,post.DELAY),'Decode call and preserved delay')
    patches.append((post.CALLSITE,post.PREIMAGE,0x0c000000|((c['postdecode']['labels']['entry']>>2)&0x3ffffff)))
    need(struct.unpack_from('<II',original,2048+frame_service.CALLSITE-0x80030000)==(frame_service.PREIMAGE,frame_service.DELAY),'Exact native main DrawSync call/delay')
    patches.append((frame_service.CALLSITE,frame_service.PREIMAGE,0x0c000000|((c['frame_service']['labels']['entry']>>2)&0x3ffffff)))
    need(struct.unpack_from('<I',original,2048+voltes.HOOK-0x80030000)[0]==voltes.ORIGINAL,'Exact original graphics20 table word')
    patches.append((voltes.HOOK,voltes.ORIGINAL,c['voltes_scene2_cut']['labels']['entry']))
    need(struct.unpack_from('<II',map_bytes,post.PATCH-0x80116370)==post.PAIR,'Runtime MAP patch preimage')
    result=make_contract(target,MEM8_SHA,core,patches,layout.CODE,layout.CODE_END,init_entry=m['init_entry'],
      metadata_ranges=[(layout.CODE_END,0x80220000)],data_ranges=[(0x80220000,layout.END)])
    return core,result,m
