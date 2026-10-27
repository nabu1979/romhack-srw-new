# SPDX-License-Identifier: MIT
"""Typed unverified addition to exact v010 music/accepted v007 core.
No media generation; original code order and every existing feature retained.
"""
import copy
from resident_loader import Asm,need,sha,make_contract
import music_cache_extension as music
import music_scatter_contract as scatter
import early_confirmation_buffer as buffer
import early_confirmation_owner as owner
import early_confirmation_hooks as hooks
STATE=0x80251000;OWNER=0x80251100;INSTALLED=0x80251220;END=0x80251230

def generate(catalog,dirs,revision):
 old,om=music.generate(catalog,dirs,revision);oldused=om['extension_used_bytes']
 ext=bytearray(old[65536:65536+oldused]);cursor=music.BASE+oldused;parts={}
 def add(name,result):
  nonlocal cursor
  b,a=result;need(cursor==a.base,'component address');need(cursor+len(b)<=music.BASE+music.CAPACITY,'unchanged16KiB extension reservation')
  start=cursor-music.BASE;ext.extend(b);cursor=(cursor+len(b)+15)&~15;ext.extend(bytes(cursor-music.BASE-len(ext)))
  parts[name]={'base':a.base,'bytes':len(b),'sha256':sha(b),'labels':dict(a.labels)};return a
 ba=add('buffer',buffer.generate(cursor,STATE))
 oa=add('owner',owner.generate(cursor,OWNER,ba.labels,ready=INSTALLED,native_ready=0x80211A04,epoch=0x80211A0C,adapter_gen=0x80211000))
 legacy=om['legacy_layout']['components']
 ha=add('hooks',hooks.generate(cursor,owner=oa.labels,owner_state=OWNER,installed=INSTALLED,legacy_ready=0x80211A04,
  legacy_player=legacy['mapped_adapter']['labels']['player'],legacy_bridges=legacy['postcommit_dispatch']['labels'],adapter_state=0x80211000))
 a=Asm(cursor);a.label('init');a.add('sp','sp',-24);a.sw('ra',16,'sp');a.call(om['init_entry']);a.ck('v0',1,'done')
 a.li('t0',STATE);a.li('t1',END);a.label('zero');a.sw('zero',0,'t0');a.add('t0','t0',4);a.b(5,'t0','t1','zero')
 a.label('done');a.load('ra',16,'sp');a.add('sp','sp',24);a.jr('ra');ia=add('init',(a.finish(),a))
 used=cursor-music.BASE;stored=(used+2047)&~2047;need(stored<=music.CAPACITY,'sector padding fits existing reservation');ext.extend(bytes(stored-len(ext)))
 image=old[:65536]+bytes(ext);sm=scatter.build(old[:65536],bytes(ext),metadata_bytes=END-music.META)
 need(image[:65536+oldused]==old[:65536+oldused],'all old executable bytes unchanged')
 spans=om['spans']+[{'name':'early:'+n,'start':p['base'],'end':p['base']+p['bytes']}for n,p in parts.items()]
 spans +=[{'name':'early_buffer','start':STATE,'end':STATE+buffer.STATE_SIZE},{'name':'early_owner','start':OWNER,'end':OWNER+owner.SIZE},{'name':'early_ready','start':INSTALLED,'end':INSTALLED+4}]
 spans.sort(key=lambda x:x['start']);need(all(x['end']<=y['start']for x,y in zip(spans,spans[1:])),'old/new code/state/payload nonalias')
 return image,{'status':'UNVERIFIED_EARLY_INPUT_CANDIDATE','components':parts,'legacy_music':om,'scatter_manifest':sm,'image_sha256':sha(image),
  'init_entry':ia.labels['init'],'extension_used_bytes':used,'extension_stored_bytes':stored,'old_executable_bytes_preserved':65536+oldused,'spans':spans,
  'profile':{'catalog':catalog,'directory_words':{str(k):list(v)for k,v in dirs.items()},'revision':revision}}

def patches(m):
 om=m['legacy_music'];legacy=om['legacy_layout'];hp=m['components']['hooks']['labels']
 out=music.old_patches(legacy)+[(p,scatter.ORIGINAL_READ_JAL,0x0C000000|((om['reader_entry']>>2)&0x3FFFFFF))for p in scatter.MUSIC_SITES]
 dispatch_sites={music.legacy.old.HOOKS[n][0]:n for n in ('dispatch','root','restore')}
 out=[(p,pre,0x08000000|((hp[dispatch_sites[p]]>>2)&0x3FFFFFF))if p in dispatch_sites else(p,pre,v)for p,pre,v in out]
 for name,(p,target)in {**hooks.PRECALLS,'postdecode':hooks.POSTDECODE}.items():out.append((p,0x0C000000|((target>>2)&0x3FFFFFF),0x0C000000|((hp[name]>>2)&0x3FFFFFF)))
 need(len({x[0]for x in out})==len(out),'distinct exact hook sites');return out

def contract(original,target,map_bytes,catalog,dirs,revision,target_profile):
 _,oldc,_=music.contract(original,target,map_bytes,catalog,dirs,revision,target_profile)
 image,m=generate(catalog,dirs,revision)
 c=make_contract(target,sha(target),image,patches(m),0x80200000,0x80210000,init_entry=m['init_entry'],metadata_ranges=[(0x80210000,0x80220000)],
  data_ranges=[(0x80220000,0x8023D000),(music.META,END),scatter.PAYLOAD],scatter_manifest=m['scatter_manifest'],target_profile=target_profile)
 c['music_reader_entry']=m['legacy_music']['reader_entry'];c['early_confirmation_profile']=copy.deepcopy(m['profile']);validate_loader(c);return image,c,m

def validate_loader(c):
 p=c['early_confirmation_profile'];image,m=generate(p['catalog'],{int(k):v for k,v in p['directory_words'].items()},p['revision'])
 need(c['scatter_manifest']==m['scatter_manifest'],'source-generated early scatter exact');need(c['init_entry']==m['init_entry'],'exact new initializer')
 need([tuple(x)for x in c['patches']]==patches(m),'exact early hooks; no other native changes')
 base=copy.deepcopy(c);om=m['legacy_music'];base['patches']=music.old_patches(om['legacy_layout'])+[(p,scatter.ORIGINAL_READ_JAL,0x0C000000|((om['reader_entry']>>2)&0x3FFFFFF))for p in scatter.MUSIC_SITES]
 need(c['music_reader_entry']==om['reader_entry'],'old music reader preserved')
 return scatter.bind_loader_contract(base,music.old_patches(om['legacy_layout']),om['reader_entry'])
