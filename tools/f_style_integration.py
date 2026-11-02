# SPDX-License-Identifier: MIT
"""Integration primitives for NEW v015; source models do not prove live visuals."""
import struct
from resident_loader import Asm,need

def initializer(base,music_init,prepared_init,display_init):
 a=Asm(base);a.label('init');a.add('sp','sp',-24);a.sw('ra',16,'sp')
 # Existing initializer authenticates inherited setup and leaves cache invalid.
 a.call(music_init);a.ck('v0',1,'done')
 # New mutable state is disjoint from code, legacy lease and music payload.
 a.li('t0',0x80280000);a.li('t1',0x80290000);a.label('clear')
 a.sw('zero',0,'t0');a.add('t0','t0',4);a.b(5,'t0','t1','clear')
 for entry in (prepared_init,display_init):
  if entry is not None:a.call(entry);a.ck('v0',1,'done')
 a.li('v0',1);a.label('done');a.load('ra',16,'sp');a.add('sp','sp',24);a.jr('ra')
 return a.finish(),a

def replace_core_words(core,patches):
 out=bytearray(core);seen=set()
 for address,before,after in patches:
  off=address-0x80200000;need(0<=off<=len(out)-4 and off%4==0 and address not in seen,'owned unique core word')
  need(struct.unpack_from('<I',out,off)[0]==before,'original core instruction')
  struct.pack_into('<I',out,off,after);seen.add(address)
 return bytes(out)

def changed_words(before,after,base):
 need(len(before)==len(after) and len(before)%4==0,'same-size component replacement')
 return [(base+o,struct.unpack_from('<I',before,o)[0],struct.unpack_from('<I',after,o)[0])for o in range(0,len(before),4)if before[o:o+4]!=after[o:o+4]]

def change_immediate(blob,base,register,before,after):
 """Change exactly one generated two-instruction constant, no byte guessing."""
 a=Asm(base);a.li(register,before);old=a.finish()
 a=Asm(base);a.li(register,after);new=a.finish()
 need(len(old)==len(new)==8,'two-word full address')
 offsets=[i for i in range(0,len(blob)-7,4)if blob[i:i+8]==old]
 need(len(offsets)==1,'unique generated immediate preimage')
 off=offsets[0];return blob[:off]+new+blob[off+8:]

def prepared_components(core,legacy,base=0x80260000):
 import prepared_confirmation as p
 import skip_component_layout as layout
 import map_postdecode_hook as post
 import mapped_prompt_receipt_bridge as bridge
 c=legacy['components'];ready=layout.ADDR['postdecode']+post.READY
 b,a=p.generate(base,layout.ADDR['adapter'],c['mapped_adapter']['labels'],ready)
 cursor=(base+len(b)+15)&~15
 d,da=p.generate_postdecode(cursor,c['postdecode']['labels']['entry'],ready)
 out=b+b'\0'*(cursor-base-len(b))+d;edits=[]
 x=c['receipt_bridge'];off=x['base']-layout.CODE;old=core[off:off+x['bytes']]
 labels=dict(c['mapped_adapter']['labels']);labels.update(a.labels)
 replacement,_=bridge.generate(x['base'],layout.ADDR['adapter'],layout.ADDR['old'],labels,c['old_anchored_core']['labels'],ready_address=ready)
 edits+=changed_words(old,replacement,x['base'])
 x=c['postdecode'];off=x['base']-layout.CODE;old=core[off:off+x['bytes']]
 edits+=p.postdecode_core_edits(old,x['base'],c['mapped_adapter']['labels']['player'],a.labels['player'],da.labels['after_native'])
 return out,dict(adapter_entries=dict(a.labels),postdecode_entries=dict(da.labels),core_edits=edits,bytes=len(out),base=base,boot_hooks=[(p.FORMATTER_TABLE,p.NATIVE_FORMATTER,a.labels['formatter'])])

def generate(original,target,map_bytes,music_profile,target_profile,f_assets):
 """Build the complete F-style candidate; no input-only delivery mode."""
 import music_cache_extension as music
 import f_style_scatter as scatter
 import f_style_asset_init as assets_init
 import f_style_tasks as tasks
 import skip_component_layout as layout
 import skip_full_resident as legacy_module
 import map_asset_preflight as assets
 import mapped_final_prompt_adapter as adapter
 import map_postdecode_hook as post
 import resident_loader as loader
 need(loader.sha(original)==loader.ORIGINAL_SHA and loader.sha(map_bytes)==legacy_module.MAP_SHA,'authenticated original inputs')
 need(music.END==scatter.MUSIC_METADATA_END,'fixed adopted music metadata ownership')
 baseline,meta=music.generate(music_profile['catalog'],{int(k):v for k,v in music_profile['directory_words'].items()},music_profile['revision'])
 core=baseline[:65536];legacy=meta['legacy_layout'];c=legacy['components']
 prepared,pm=prepared_components(core,legacy,scatter.BASE)
 need(len(prepared)<=0x4000,'input code reservation')
 extension=bytearray(prepared.ljust(0x4000,b'\0'))
 groups={};cursor=layout.ADDR['decoded']
 for index,offset,packed,size,crc in assets.GROUPS:groups[index]=cursor;cursor+=size
 code,aa=assets_init.generate(scatter.BASE+len(extension),groups,f_assets)
 extension.extend(code);extension.extend(bytes((-len(extension))%16))
 code,tm=tasks.integrated_components(scatter.BASE+len(extension),core,legacy,palette_show=aa.labels['palette_show'],palette_hide=aa.labels['digit_hide'])
 extension.extend(code);extension.extend(bytes((-len(extension))%16))
 init,ia=initializer(scatter.BASE+len(extension),meta['init_entry'],pm['adapter_entries']['init'],None)
 extension.extend(init);extension.extend(bytes((-len(extension))%2048));extension=bytes(extension)
 edits=list(pm['core_edits'])+list(tm['core_edits'])
 # Replace precisely the old per-presentation MISS addon call. Its producer
 # already authenticates/copies pristine assets every time; never cold-only.
 master=c['presentation_master'];off=master['base']-layout.CODE
 part=core[off:off+master['bytes']]
 old_call=0x0c000000|((c['miss_addon']['base']>>2)&0x3ffffff)
 new_call=0x0c000000|((aa.labels['entry']>>2)&0x3ffffff)
 locations=[i for i in range(0,len(part),4)if struct.unpack_from('<I',part,i)[0]==old_call]
 need(len(locations)==1,'unique prior asset-addon callback')
 edits.append((master['base']+locations[0],old_call,new_call))
 sm=scatter.build(core,baseline[65536:],extension,edits)
 image=replace_core_words(core,edits)+baseline[65536:]+extension
 patches=music.old_patches(legacy)+[(p,scatter.old.ORIGINAL_READ_JAL,0x0c000000|((meta['reader_entry']>>2)&0x3ffffff))for p in scatter.old.MUSIC_SITES]
 patches=[(address,before,(0x08000000|((pm['adapter_entries']['counter']>>2)&0x3ffffff)) if address==adapter.HOOKS['counter'][0] else (0x0c000000|((pm['postdecode_entries']['entry']>>2)&0x3ffffff)) if address==post.CALLSITE else after)for address,before,after in patches]
 patches+=pm['boot_hooks']+tm['boot_hooks']
 contract=loader.make_contract(target,loader.sha(target),image,patches,layout.CODE,layout.CODE_END,init_entry=ia.labels['init'],metadata_ranges=[(0x80210000,0x80220000)],data_ranges=[(0x80220000,layout.END),tuple(sm['metadata']),scatter.STATE,scatter.old.PAYLOAD],scatter_manifest=sm,target_profile=target_profile)
 report=dict(schema='new-f-style-combined-candidate-v1',status='UNVERIFIED_LIVE_TRIAL_CANDIDATE',prepared=pm,display=tm,asset_callbacks=dict(aa.labels),asset_patch_count=len(aa.patch_plan),init_entry=ia.labels['init'],core_edits=edits,extension_bytes=len(extension),runtime_verified=False,visual_equality_verified=False)
 return image,contract,report
