"""Private read-only comparison of captured v005 lease/palette/VRAM state.
Only this source and derived metadata JSON are written, never raw game/state data.
This is a point-in-time comparison, not emulator resume or a root-cause proof.
"""
from pathlib import Path
import hashlib,json,struct,sys,collections
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'tools'))
from map_display_lease import FIELDS,OFFSETS,PALETTE_SNAPSHOT
RUN=ROOT/'private/user_states/v005-lethal-20261027T0332'
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(b,a,n):return b[a-0x80000000:a-0x80000000+n]
def u32(b,a):return struct.unpack('<I',read(b,a,4))[0]
def rect(v,x,y,w,h):return b''.join(v[((y+i)*1024+x)*2:((y+i)*1024+x+w)*2]for i in range(h))
def diff(a,b):assert len(a)==len(b);return sum(x!=y for x,y in zip(a,b))
def ranges(xs):
 out=[]
 for x in xs:
  if out and x==out[-1][1]:out[-1][1]+=1
  else:out.append([x,x+1])
 return [[hex(a),hex(b)]for a,b in out]
def colors(chunk):
 counts=collections.Counter(x[0]&0x7fff for x in struct.iter_unpack('<H',chunk))
 return {'sha256':sha(chunk),'pixels_or_halfwords':len(chunk)//2,'RGB_nonzero_halfwords':sum(n for c,n in counts.items()if c),'RGB_zero_halfwords':counts[0]}
def framebuffer(v,bank):
 rows=[];pts=[]
 for y in range(240):
  xs=[x for x in range(320)if struct.unpack_from('<H',v,((y+bank*240)*1024+x)*2)[0]&0x7fff==0]
  rows.append(len(xs));pts.extend((x,y)for x in xs)
 runs=[]
 for y,n in enumerate(rows):
  if runs and runs[-1][2]==n:runs[-1][1]=y+1
  else:runs.append([y,y+1,n])
 return {'black_per_row_runs_start_end_count':runs,'black_bbox_screen_xyxy':None if not pts else[min(x for x,y in pts),min(y for x,y in pts),max(x for x,y in pts)+1,max(y for x,y in pts)+1]}
def main():
 r=[(RUN/f'state{i}.ram').read_bytes()for i in(1,2)]
 d=[(RUN/f'state{i}.decoded').read_bytes()for i in(1,2)]
 identities=[json.loads((RUN/f'state{i}_identity.json').read_text())for i in(1,2)]
 v=[];provenance=[]
 for i,(ram,data,ident)in enumerate(zip(r,d,identities),1):
  assert len(ram)==0x800000 and sha(ram)==ident['ram_sha256']
  assert sha(ram[0x200000:0x210000])=='74c41aeec0843ff1724c010cd865b6fa910d0f9d599890538320a42a72dc7e92'
  marker=b'\x08\x00\x00\x00GPU-VRAM';p=data.index(marker);assert data.find(marker,p+1)<0
  start=p+len(marker);end=start+1024*512*2
  assert start==0x801de0 and data[end:end+19]==b'\x0f\x00\x00\x00GPUTextureCache'
  # GPU marker + first serializedGPUSTAT field, no claim that its dynamic bits
  # alone prove all GPU/raster/scanout work completed.
  gp=data.index(b'\x03\x00\x00\x00GPU',0x800000)+7
  v.append(data[start:end])
  provenance.append({'state':i,'RAM_sha256':sha(ram),'decoded_sha256':sha(data),'resident_core_sha256':ident['resident_core_sha256'],
   'GPU_VRAM_payload_offset':hex(start),'VRAM_bytes':end-start,'GPUSTAT':hex(struct.unpack_from('<I',data,gp)[0])})
 lease=[]
 for a,n,label in FIELDS:
  pre=read(r[0],a,n);saved=read(r[1],0x80211400+OFFSETS[a],n);post=read(r[1],a,n)
  row={'address':hex(a),'bytes':n,'field':label,'pre_equals_saved':pre==saved,'post_equals_saved':post==saved,'post_saved_diff_bytes':diff(post,saved),
       'pre_sha256':sha(pre),'saved_sha256':sha(saved),'post_sha256':sha(post)}
  if a==0x800851ac:row['texture_owner_words_pre_saved_post']=[[hex(x[0])for x in struct.iter_unpack('<I',z)]for z in(pre,saved,post)]
  lease.append(row)
 assert sum(x['post_equals_saved']for x in lease)==15
 snapshot=read(r[1],0x80211400+PALETTE_SNAPSHOT,512)
 palette=[]
 for a in(0x80065504,0x80061504):
  pre=read(r[0],a,0x4000);post=read(r[1],a,0x4000)
  palette.append({'address':hex(a),'role':'native palette source'if a==0x80065504 else'native palette destination/GPU upload source',
   'pre_post_diff_bytes':diff(pre,post),'pre_post_diff_offset_ranges':ranges(i for i,(x,y)in enumerate(zip(pre,post))if x!=y),
   'first512_pre_post_saved_equal':pre[:512]==post[:512]==snapshot,'first512_sha256':sha(post[:512]),'post_sha256':sha(post)})
 assert all(x['first512_pre_post_saved_equal']for x in palette)
 regions=[]
 boxes=[('framebuffer0',(0,0,320,240)),('framebuffer1',(0,240,320,240)),('owned_texture',(322,8,60,240)),
        ('record0_text_sheet0',(704,0,128,224)),('record0_text_sheet1',(960,0,32,224)),('all_CLUT',(0,480,256,32)),('record0_text_CLUT',(0,487,256,1))]
 for name,box in boxes:
  chunks=[rect(x,*box)for x in v];row={'name':name,'rect_xywh':box,'pre_post_diff_bytes':diff(*chunks),'states':[colors(z)for z in chunks]}
  if name.startswith('framebuffer'):row['post_black_shape']=framebuffer(v[1],int(name[-1]))
  if name=='owned_texture':
   backup=read(r[1],0x80229000,28800);row['pre_post_backup_all_equal']=chunks[0]==chunks[1]==backup;row['saved_backup_sha256']=sha(backup);assert row['pre_post_backup_all_equal']
  if name=='all_CLUT':
   row['each_state_equals_native_destination_4000B']=[z==read(ram,0x80061504,0x4000)for z,ram in zip(chunks,r)];assert all(row['each_state_equals_native_destination_4000B'])
  regions.append(row)
 native=[]
 for a,n,label in ((0x800fdf7c,4,'mode1 palette interpolation amount/color'),(0x800fe004,4,'additional global control'),(0x800fe008,4,'additional global control'),
                  (0x80115dcc,184,'both drawenv'),(0x80115e84,40,'both dispenv'),(0x80164fc0,22*17*2,'visible terrain grid')):
  pre,post=[read(b,a,n)for b in r];row={'address':hex(a),'field':label,'bytes':n,'pre_post_diff_bytes':diff(pre,post)}
  if n==4:row['words']=[hex(struct.unpack('<I',z)[0])for z in(pre,post)]
  native.append(row)
 boot=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes();mp=(ROOT/'private/research/battle/main_MAP.decompressed').read_bytes()
 original_ranges=[]
 for lo,hi,source,base in ((0x800dcb04,0x800dcc54,boot,0x8002f800),(0x80124a84,0x80124ad0,mp,0x80116370)):
  native_bytes=source[lo-base:hi-base]
  assert all(read(ram,lo,hi-lo)==native_bytes for ram in r)
  original_ranges.append({'start':hex(lo),'end':hex(hi),'sha256':sha(native_bytes),'both_states_match_original':True})
 report={'status':'BOUNDED_V005_POSTCOMMIT_LEASE_PALETTE_VRAM_COMPARISON_NOT_ROOT_CAUSE_OR_RUNTIME_COMPLETION',
  'audit_source_sha256':sha(Path(__file__).read_bytes()),'inputs':provenance,'lease_fields':lease,
  'palette_comparison':palette,'VRAM_regions':regions,'native_visibility_metadata':native,
  'callbacks_pre_post':[[hex(u32(b,0x80115eac+4*i))for i in range(16)]for b in r],
  'record0_head_pre_post':[hex(u32(b,0x800f83e4))for b in r],
  'MAP_control_pre_post':[hex(u32(b,0x801576cc))for b in r],
  'palette_source_evidence':{'original_verified_ranges':original_ranges,
   'native_mode1_call':'80124ABC a3=800FDF7C;80124AC0 calls800DCB04 for8192colors',
   'factor0_branch':'800DCB24 readsu16factor;800DCB30->800DCB4C whenzero;800DCB54..74 copies each sourcehalfword to destination, ORbit15 only for nonzero colors.',
   'factor256_branch':'800DCB3C->800DCB80 uses target color for nonzero source colors; intermediate factors take native interpolation branch.',
   'captured_factor_and_color_pre_post':[[struct.unpack_from('<H',b,0xfdf7c)[0],hex(struct.unpack_from('<H',b,0xfdf7e)[0])]for b in r],
   'scope':'Only the observed native mode1 palette path. Does not assert absence of all possible screen fades, overlays, uploads, raster/scanout changes.'},
  'serialization_primary_source':{'url':'https://raw.githubusercontent.com/stenzek/duckstation/master/src/core/gpu.cpp',
   'function':'GPU::DoState','rule':'GPU-VRAM marker is followed immediately byVRAM_SIZE rawbytes, thenGPUTextureCache state. Capturedmarkerboundary/length/nextmarker and actualCLUT bytes independently cross-check extraction.'},
  'conclusions':['The owned texture rect matches pre-state and retainedbackup exactly; all captured palette/CLUT restoration equality checks pass.',
   'Texture owner0flags/source are cleared inpoststate while15otherleasefields still equaltheir savedvalues. These are texture ownership fields,notpalette pointers.',
   'Framebuffer1 hasRGBblack exactlyx0..319,y112..239; framebuffer0has48blackpixels only. This is point-in-time framebuffer data,notproof ofpersistentdisplayfailure.',
   'The mode1 palette factor iszero inbothcaptures and takesnative sourcecopy branch; the merepresence ofanopcode13 elsewhere doesnotestablish acurrentfade cause.'],
  'missing_evidence':['No resumedemulator orlaterframe observation establishes whether nativepostcommitreset completes or stalls.',
   'No instructiontrace here attributes framebuffer changes ortextureownerzero toaparticularwriter; nativepostcommit CPU/VM evidence is separate.',
   'No v005savedstate ismodified,noqueue/phaseisforced,noGPUorwholegameacceptance isclaimed.']}
 out=RUN/'PALETTE_VRAM_COMPARISON.json';out.write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'report':str(out),'SHA256':sha(out.read_bytes()),'lease_saved_post_matches':sum(x['post_equals_saved']for x in lease),'owned_texture_pre_post_backup_equal':True,'CLUT_RAM_destination_equal_both':True},indent=2))
if __name__=='__main__':main()
