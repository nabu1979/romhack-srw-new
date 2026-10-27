# SPDX-License-Identifier: MIT
"""UNFINISHED source-only resident component layout, never a playable build.

No ROM/assets are read or emitted. No BOOT/MAP hooks or callback placeholders
are published. All real lifecycle callbacks are linked; complete initialization and native
hook publication remain absent. No binary here is installable.
"""
import hashlib,zlib
import skip_single_press_v2 as old
import mapped_final_prompt_adapter as adapter
import mapped_prompt_receipt_bridge as bridge
import map_postdecode_hook as post
import map_asset_preflight as asset
import map_asset_decode_cache as asset_cache
import voltes_scene2_cut as voltes
import map_miss_asset as miss
import skip_result_plan as plan
import skip_live_snapshot as snapshot
import map_display_lease as lease
import map_vram_transaction as gpu
import map_task_driver as task
import map_normal_presentation_guard as normal
import map_presentation_transaction as transaction
import map_event_sequencer as sequence
import skip_presentation_master as master
import skip_presentation_controller as controller
import skip_display_gate as gate
import skip_frame_service as frame_service
import postcommit_resource_guard as join_resources
import postcommit_runtime_contract as join_ownership
import postcommit_join_native as join_token
import postcommit_dispatch_wrapper as join_dispatch
CODE=0x80200000;CODE_END=0x80210000;END=0x8023D000
ADDR={'old':0x80210000,'adapter':0x80211000,'controller':0x80211100,
 'gpu':0x80211200,'lease':0x80211400,'asset':0x80211800,'task':0x80211900,
 'postdecode':0x80211a00,'master':0x80211b00,'seal':0x80211c00,
 'sequence':0x80211d00,'transaction':0x80211e00,'actors':0x80212400,'snapshot':0x80212000,
 'refresh':0x80212080,'plan':0x80212100,'scripts':0x80212200,
 'join_token':0x80212700,'join_resources':0x80212800,
 'asset_cache':0x80231000,'pristine':0x80232000,
 'packed':0x80213000,'decoded':0x80218000,'pool':0x80223000,'backup':0x80229000}

def validate_spans(spans):
    for row in spans:
        lo,hi=row['start'],row['end']
        if lo&3 or not CODE<=lo<hi<=END:raise ValueError('invalid span '+row['name'])
    ordered=sorted(spans,key=lambda r:r['start'])
    for left,right in zip(ordered,ordered[1:]):
        if left['end']>right['start']:raise ValueError('overlap '+left['name']+' / '+right['name'])

def generate():
    segments=[];components={};cursor=CODE;spans=[]
    def add(name,result):
        nonlocal cursor
        blob,a=result[:2]
        if a.base!=cursor:raise ValueError('unexpected component base '+name)
        if cursor+len(blob)>CODE_END:raise ValueError('64KiB resident code exhausted')
        for label,target in a.labels.items():
            if target&3 or not cursor<=target<=cursor+len(blob):raise ValueError('label bounds '+name+':'+label)
        components[name]={'base':cursor,'bytes':len(blob),'sha256':hashlib.sha256(blob).hexdigest(),
                          'crc32':f'{zlib.crc32(blob)&0xffffffff:08x}','labels':dict(a.labels)}
        segments.append((cursor,blob));spans.append({'name':'code:'+name,'start':cursor,'end':cursor+len(blob)})
        cursor=(cursor+len(blob)+15)&~15
        return a
    oa=add('old_anchored_core',old.generate())
    aa=add('mapped_adapter',adapter.generate(cursor,ADDR['adapter'],ready_address=ADDR['postdecode']+post.READY))
    add('receipt_bridge',bridge.generate(cursor,ADDR['adapter'],ADDR['old'],aa.labels,oa.labels,ready_address=ADDR['postdecode']+post.READY))
    add('postdecode',post.generate(cursor,ADDR['postdecode'],aa.labels['player'],enable_epoch=True))
    groups={};p=ADDR['decoded']
    for idx,off,n,size,crc in asset.GROUPS:groups[idx]=p;p+=size
    assert p-ADDR['decoded']==43136
    add('asset_preflight',asset.generate(decoded_capacity=43136,base=cursor,state=ADDR['asset'],
          packed=ADDR['packed'],decoded=ADDR['decoded'],end=ADDR['pool']))
    ac=add('asset_decode_cache',asset_cache.generate(cursor,components['asset_preflight']['base'],
        components['asset_preflight']['labels']['crc'],state=ADDR['asset'],packed=ADDR['packed'],decoded=ADDR['decoded'],
        cache_state=ADDR['asset_cache'],cache_data=ADDR['pristine'],root_field=0x8007253C,
        gen_field=old.STATE+old.GEN,map_epoch_field=ADDR['postdecode']+post.EPOCH))
    add('miss_addon',miss.generate(cursor,{i:groups[i]for i in (0,1,2,3)}))
    add('result_plan',plan.generate(base=cursor))
    add('live_snapshot',snapshot.generate(cursor,ADDR['snapshot']))
    add('refresh_snapshot',snapshot.generate(cursor,ADDR['refresh']))
    la=add('cpu_lease',lease.generate(base=cursor,state=ADDR['lease'],pool=ADDR['pool'],
        texture=groups[0],palette0=groups[1],tiles=groups[2],frames=groups[3],palette7=groups[7],end=END))
    # Resource guard admits texture0 RECT322,8,60,240, not helper default2,8.
    ga=add('gpu_transaction',gpu.generate(cursor,ADDR['gpu'],ADDR['backup'],rect=(322,8,60,240),texture_source=groups[0]))
    tr=task.generate(base=cursor,state=ADDR['task'],scripts=ADDR['scripts'],scripts_end=0x80213000,
                     lease_state=ADDR['lease'],pool=ADDR['pool'])
    ta=add('task_driver',tr);script,sa=tr[2:4]
    na=add('normal_guard',normal.generate(cursor))
    txa=add('presentation_transaction',transaction.generate(cursor,ADDR['transaction'],ADDR['gpu'],ADDR['lease'],
         {'gpu':components['gpu_transaction']['base'],'setup':la.labels['setup'],
          'palette_only':la.labels['restore_palette_only'],'restore':la.labels['restore']}))
    # Two-pass sizing only. The temporary forward symbol has no generated body
    # and no provisional bytecode is retained or exposed in returned segments.
    seq_base=cursor
    sizing=sequence.generate(ta.labels['start'],ta.labels['poll'],CODE_END-4,base=seq_base,
         state=ADDR['sequence'],plan=ADDR['plan'],seal=ADDR['seal'],end=END,submission_barrier=True)
    master_base=(seq_base+len(sizing[0])+15)&~15
    se=sizing[1].labels
    callbacks={'normal_admit':na.labels['admit'],'normal_live':na.labels['shared_live'],
      'snapshot':components['live_snapshot']['base'],'refresh':components['refresh_snapshot']['base'],
      'plan':components['result_plan']['base'],'assets':ac.labels['entry'],
      'miss':components['miss_addon']['base'],'transaction':components['presentation_transaction']['base'],
      'sequence_init':se['init'],'sequence_start':se['start'],'sequence_step':se['step'],
      'gpu':components['gpu_transaction']['base'],'lease_validate':la.labels['validate_active']}
    mr=master.generate(master_base,callbacks,state=ADDR['master'],seal=ADDR['seal'],actors=ADDR['actors'],
      snapshot=ADDR['snapshot'],refresh=ADDR['refresh'],plan=ADDR['plan'],lease_state=ADDR['lease'],
      gpu_state=ADDR['gpu'],task_state=ADDR['task'],sequence_state=ADDR['sequence'],
      ready=ADDR['postdecode']+post.READY,frame_address=0x800FE024,retire_player_prompt=True)
    sr=sequence.generate(ta.labels['start'],ta.labels['poll'],mr[1].labels['fence'],base=seq_base,
         state=ADDR['sequence'],plan=ADDR['plan'],seal=ADDR['seal'],end=END,submission_barrier=True)
    if len(sr[0])!=len(sizing[0]) or sr[1].labels!=se:raise ValueError('forward-link size/label drift')
    add('event_sequence',sr);ma=add('presentation_master',mr)
    cc={name:ma.labels[name]for name in controller.NAMES}
    ca=add('presentation_controller',controller.generate(cursor,ADDR['controller'],cc))
    jr=add('postcommit_resources',join_resources.generate(cursor,ADDR['join_resources'],na.labels['admit'],
        lease_state=ADDR['lease'],asset_state=ADDR['asset'],packed_ptr=ADDR['packed']))
    jo=add('postcommit_ownership',join_ownership.generate(cursor,controller=ADDR['controller'],master=ADDR['master'],
        transaction=ADDR['transaction'],gpu=ADDR['gpu'],lease=ADDR['lease'],task=ADDR['task'],sequence=ADDR['sequence'],
        ready=ADDR['postdecode']+post.READY,capture=jr.labels['capture'],check=jr.labels['check']))
    jt=add('postcommit_token',join_token.generate(cursor,ADDR['join_token'],jo.labels['capture'],jo.labels['check'],
        root_field=0x8007253C,ready_address=ADDR['postdecode']+post.READY))
    jd=add('postcommit_dispatch',join_dispatch.generate(cursor,observe=jt.labels['observe'],reset=jt.labels['reset'],
        resource_clear=jr.labels['clear'],bridge={n:components['receipt_bridge']['labels'][n]for n in ('dispatch','root','restore')},
        asset_cache_reset=ac.labels['reset']))
    dg=add('display_gate',gate.generate(cursor,ADDR['controller'],components['presentation_controller']['base'],
                                     ma.labels['integrity'],0x800FE024,scheduled=True,
                                     cleanup_states=(ADDR['transaction'],ADDR['gpu'],ADDR['lease'],ADDR['task']),sequence_state=ADDR['sequence'],
                                     join_mint=jt.labels['mint'],join_reset=jt.labels['reset']))
    fs=add('frame_service',frame_service.generate(cursor,ADDR['controller'],dg.labels['owner_check'],
                                                ma.labels['integrity'],ca.base))
    vs=add('voltes_scene2_cut',voltes.generate(cursor,components['asset_preflight']['labels']['crc']))
    # Every real callback must name an actual instruction, not a data label,
    # reserved state, padding, unresolved forward symbol or invented body.
    linked_entries={**{'master.'+k:v for k,v in callbacks.items()},
                    **{'controller.'+k:v for k,v in cc.items()},
                    'sequence.fence':ma.labels['fence'],'sequence.start':ta.labels['start'],
                    'sequence.poll':ta.labels['poll'],'gate.integrity':ma.labels['integrity'],
                    'gate.controller':components['presentation_controller']['base'],
                    'frame.owner':dg.labels['owner_check'],'frame.integrity':ma.labels['integrity'],
                    'frame.controller':ca.base,
                    'postcommit.normal_admit':na.labels['admit'],'postcommit.capture':jr.labels['capture'],
                    'postcommit.check':jr.labels['check'],'postcommit.owned_capture':jo.labels['capture'],
                    'postcommit.owned_check':jo.labels['check'],'postcommit.observe':jt.labels['observe'],
                    'postcommit.mint':jt.labels['mint'],'postcommit.reset':jt.labels['reset'],
                    'assetcache.preflight':components['asset_preflight']['base'],
                    'assetcache.crc':components['asset_preflight']['labels']['crc'],
                    'assetcache.reset':ac.labels['reset'],
                    'voltes.crc':components['asset_preflight']['labels']['crc']}
    actual_words={address for p,blob in segments for address in range(p,p+len(blob),4)}
    if any(v not in actual_words for v in linked_entries.values()):raise ValueError('unresolved callback target')
    states={'old':256,'adapter':adapter.STATE_SIZE,'controller':32,'gpu':gpu.STATE_BYTES,
            'lease':lease.STATE_BYTES,'asset':32,'task':32,'postdecode':post.STATE_BYTES,'master':64,'seal':32,'sequence':sequence.SIZE,
            'transaction':transaction.STATE_BYTES,'actors':712,
            'snapshot':112,'refresh':112,'plan':40,'join_token':join_token.SIZE,'join_resources':join_resources.STATE_BYTES,'asset_cache':asset_cache.CACHE_SIZE}
    for name,n in states.items():spans.append({'name':'state:'+name,'start':ADDR[name],'end':ADDR[name]+n})
    for name,n in [('scripts',len(script)),('packed',0x5000),('pool',lease.POOL_BYTES),('backup',gpu.BUFFER_BYTES),('pristine',asset.DECODED_BYTES)]:
        spans.append({'name':'data:'+name,'start':ADDR[name],'end':ADDR[name]+n})
    for idx,off,n,size,crc in asset.GROUPS:spans.append({'name':'decoded:'+str(idx),'start':groups[idx],'end':groups[idx]+size})
    validate_spans(spans)
    if lease.STATE_BYTES!=776:raise ValueError('lease state contract changed')
    for label,p in sa.labels.items():
        if not ADDR['scripts']<=p<ADDR['scripts']+len(script):raise ValueError('script label')
    code=bytearray(CODE_END-CODE)
    for p,b in segments:code[p-CODE:p-CODE+len(b)]=b
    manifest={'status':'UNFINISHED_NOT_INSTALLABLE','source_only':True,'installable':False,
      'code_base':CODE,'code_capacity':65536,'code_used_through':cursor,'code_free_tail':CODE_END-cursor,
      'code_sha256':hashlib.sha256(code).hexdigest(),'code_crc32':f'{zlib.crc32(code)&0xffffffff:08x}',
      'components':components,'spans':spans,'addresses':ADDR.copy(),'decoded_groups':groups,
      'script_labels':dict(sa.labels),'script_sha256':hashlib.sha256(script).hexdigest(),
      'real_callback_entries':linked_entries,'two_pass_forward_links_resolved':True,
      'links':{'postdecode_player_target':aa.labels['player'],'bridge_adapter_observe':aa.labels['observe'],'bridge_adapter_reset':aa.labels['reset'],
               'bridge_old_dispatch':oa.labels['dispatch'],'bridge_old_root':oa.labels['root'],'bridge_old_restore':oa.labels['restore']},
      'map_epoch_address':ADDR['postdecode']+post.EPOCH,'asset_cache_enabled':True,
      'voltes_scene2_cut':{'entry':vs.labels['entry'],'table_hook':voltes.HOOK,'original_handler':voltes.ORIGINAL,'site':voltes.SITE,'target':voltes.TARGET,'scope':'first episode animation0200 exact scenario/script/task; one white'},
      'ready_address':ADDR['postdecode']+post.READY,'texture_rect':[322,8,60,240],
      'unlinked':['complete init/CRC/readiness publication',
                  'BOOT/MAP hook publication and original preimage verification','actual GPU/gameplay acceptance'],
      'forbidden_old_hook_publication':['old raw','old poll','old player21','old branch bypass'],
      'note':'Old core bytes retained only for anchored dispatch/root/restore dependencies; presence is not permission to publish its former hooks. No fake callback bodies exist.'}
    return bytes(code),script,manifest
