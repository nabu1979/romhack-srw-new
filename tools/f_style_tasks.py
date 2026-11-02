# SPDX-License-Identifier: MIT
"""F06 combined presentation; native NEW tasks, no result/HP writes.

Owned 7C wrappers isolate NEW's shared number/gauge scratch while both tasks
run, preserving normal handler fallback. The event sequencer's provenance
validator is retained; a side is one combined task, never number then gauge.
"""
import struct
from resident_loader import Asm,need
import f_style_scripts as scripts_module
import map_event_sequencer as sequence
NATIVE={9:0x800f4714,10:0x800f4800,13:0x800f49ec,14:0x800f4c5c}
TABLE=0x800fd5f8
SIGNAL=0x800FEB3C

def sequencer(task_start,task_poll,fence,**kw):
 blob,a,c=sequence.generate(task_start,task_poll,fence,**kw)
 out=bytearray(blob);target=a.labels['event_done'];found=[]
 for off in range(0,len(out),4):
  w=struct.unpack_from('<I',out,off)[0];ip=a.base+off
  imm=w&65535;imm=imm-65536 if imm&32768 else imm
  if w>>26==5 and ip+4+imm*4==target:
   found.append(off);struct.pack_into('<I',out,off,(4<<26)|(w&65535))
 need(len(found)==1,'one original second-stage branch')
 return bytes(out),a,c

def generate(*,base,state,extra,scripts,scripts_end,lease_state,pool,
             number_config=scripts_module.NUMBER_CONFIG,gauge_config=scripts_module.GAUGE_CONFIG,
             palette_show=None,palette_hide=None,move_native=0x800f5b6c):
 need(all(v%4==0 for v in (base,state,extra,scripts,scripts_end,lease_state,pool)), 'aligned owned layout')
 need(palette_show is not None and palette_hide is not None,'exact palette callbacks required')
 script,sa=scripts_module.generate(scripts,scripts_end,number_config,gauge_config)
 a=Asm(base)
 # old task32-byte layout remains visible to master: phase0,token12.
 # extra: phase0,delay4,seen8,number_current12,number_value16,gauge_current20
 def read(addr,r='t0',width=4):a.li('t6',addr);a.load(r,0,'t6',width)
 def write(addr,r,width=4):a.li('t6',addr);a.i(43 if width==4 else 40,r,'t6',0,'store')
 def check(addr,value,fail='reject'):read(addr);a.ck('t0',value,fail)
 def owner():
  a.b(4,'a0','zero','reject');check(lease_state,1);read(lease_state+4);a.b(5,'a0','t0','reject');check(0x80116328,pool)
 def empty(label,fail):
  a.li('t0',pool);a.li('t1',24576//4);a.label(label);a.load('t2',0,'t0');a.b(5,'t2','zero',fail)
  a.add('t0','t0',4);a.add('t1','t1',-1);a.b(5,'t1','zero',label)
 def ret(value):a.li('v0',value);a.jump('return_saved')
 def enqueue(name):
  # Configuration is installed only within owned native handlers; allocating
  # another task must not overwrite an already live gauge's configuration.
  a.li('t0',sa.labels['main_'+name]+15);write(0x800FDC48,'t0');a.call(0x8014CDF0)
  read(state+4);write(0x800FDC48,'t0');a.ck('v0',0x6008,'fault')
 a.label('start');owner();check(state,0);check(state+12,0)
 a.b(4,'a1','zero','kind_ok');a.li('t0',3);a.b(5,'a1','t0','reject');a.b(5,'a3','zero','reject')
 a.label('kind_ok');a.i(11,'t0','a2',72,'sltiu');a.b(4,'t0','zero','reject')
 a.rr(35,'t0','zero','a3','subu');a.li('t1',0x20000);a.rr(43,'t0','t0','t1','sltu');a.b(4,'t0','zero','reject')
 a.shift(0,'t0','a2',5);a.li('t1',0x80100E47);a.rr(33,'t0','t0','t1','addu');a.load('t0',0,'t0',1);a.i(12,'t0','t0',1,'andi');a.b(5,'t0','zero','reject')
 empty('start_empty','reject');write(state+8,'ra');write(state+12,'a0');write(state+16,'a1')
 read(0x800FDC48);write(state+4,'t0');a.li('t0',1);write(state,'t0')
 for off in range(0,24,4):write(extra+off,'zero')
 write(0x8015BA9C,'a2');write(0x8015BAA0,'a3')
 read(SIGNAL);a.li('t1',0xfffffff8);a.rr(36,'t0','t0','t1','and');write(SIGNAL,'t0')
 a.b(5,'a1','zero','start_miss');a.b(4,'a3','zero','start_number')
 a.li('t0',1);write(extra,'t0');enqueue('gauge');ret(1)
 a.label('start_number');a.li('t0',3);write(extra,'t0');enqueue('number');ret(1)
 a.label('start_miss');a.li('t0',5);write(extra,'t0');a.call(palette_show);enqueue('miss');ret(1)
 a.label('poll');owner();check(state,1);read(state+12);a.b(5,'a0','t0','reject');write(state+8,'ra')
 # Observe actual task IP membership before admitting a ready signal.
 a.li('t0',pool);a.li('t1',96);a.li('t4',0);a.label('scan')
 a.load('t2',0xf0,'t0');a.b(4,'t2','zero','scan_next')
 a.li('t3',sa.labels['number']);a.rr(43,'t3','t2','t3','sltu');a.b(5,'t3','zero','fault')
 a.li('t3',scripts+len(script));a.rr(43,'t3','t2','t3','sltu');a.b(4,'t3','zero','fault')
 a.li('t3',sa.labels['gauge']);a.rr(43,'t3','t2','t3','sltu');a.b(5,'t3','zero','seen_number')
 a.li('t3',sa.labels['miss']);a.rr(43,'t3','t2','t3','sltu');a.b(5,'t3','zero','seen_gauge')
 a.i(13,'t4','t4',4,'ori');a.jump('scan_next')
 a.label('seen_gauge');a.i(13,'t4','t4',2,'ori');a.jump('scan_next')
 a.label('seen_number');a.i(13,'t4','t4',1,'ori')
 a.label('scan_next');a.add('t0','t0',256);a.add('t1','t1',-1);a.b(5,'t1','zero','scan')
 read(extra+8);a.rr(37,'t0','t0','t4','or');write(extra+8,'t0');a.mov('t4','t0')
 read(extra);a.li('t1',1);a.b(4,'t0','t1','phase_gauge');a.li('t1',2);a.b(4,'t0','t1','phase_digits')
 a.li('t1',3);a.b(4,'t0','t1','phase_number');a.li('t1',5);a.b(4,'t0','t1','phase_miss');a.li('t1',4);a.b(5,'t0','t1','fault')
 read(extra+4);a.add('t0','t0',1);write(extra+4,'t0');a.i(11,'t1','t0',10,'sltiu');a.b(5,'t1','zero','pending')
 empty('retire_empty','pending');write(state,'zero');write(state+12,'zero');ret(2)
 a.label('phase_gauge');a.i(12,'t0','t4',2,'andi');a.b(4,'t0','zero','pending')
 read(SIGNAL);a.i(12,'t0','t0',2,'andi');a.b(4,'t0','zero','pending');a.call(palette_show);a.li('t0',2);write(extra,'t0');a.jump('pending')
 a.label('phase_digits');enqueue('number');a.li('t0',3);write(extra,'t0');a.jump('pending')
 a.label('phase_number');a.i(12,'t0','t4',1,'andi');a.b(4,'t0','zero','pending');a.jump('check_done')
 a.label('phase_miss');a.i(12,'t0','t4',4,'andi');a.b(4,'t0','zero','pending')
 a.label('check_done');read(SIGNAL);a.i(12,'t0','t0',1,'andi');a.b(4,'t0','zero','pending')
 a.call(palette_hide);a.li('t0',4);write(extra,'t0');write(extra+4,'zero')
 a.label('pending');ret(1)
 a.label('fault');read(state+4);write(0x800FDC48,'t0');a.li('t0',3);write(state,'t0');ret(0)
 a.label('return_saved');read(state+8,'ra');a.jr('ra')
 a.label('reject');a.li('v0',0);a.jr('ra')
 def guard(name):
  # Restore every register touched by admission before the original fallback.
  a.add('sp','sp',-16)
  for off,r in ((0,'t0'),(4,'t1'),(8,'t6')):a.sw(r,off,'sp')
  a.li('t0',scripts);a.rr(43,'t0','a1','t0','sltu');a.b(5,'t0','zero',name+'_fallback')
  a.li('t0',scripts+len(script));a.rr(43,'t0','a1','t0','sltu');a.b(4,'t0','zero',name+'_fallback')
  for address,value in ((state,1),(lease_state,1),(0x80116328,pool)):
   read(address);a.li('t1',value);a.b(5,'t0','t1',name+'_fallback')
  read(state+12,'t1');a.b(4,'t1','zero',name+'_fallback');read(lease_state+4);a.b(5,'t0','t1',name+'_fallback')
  a.li('t0',pool);a.rr(43,'t0','a0','t0','sltu');a.b(5,'t0','zero',name+'_fallback')
  a.li('t0',pool+24576);a.rr(43,'t0','a0','t0','sltu');a.b(4,'t0','zero',name+'_fallback')
  a.i(12,'t0','a0',255,'andi');a.b(5,'t0','zero',name+'_fallback')
 def unguard():
  for off,r in ((0,'t0'),(4,'t1'),(8,'t6')):a.load(r,off,'sp')
  a.add('sp','sp',16)
 # Four narrowly owned native calls. Preserve their result v0 and original
 # caller ABI while swapping only scratch/config for the duration of the call.
 for op,native in NATIVE.items():
  name='native_'+str(op);a.label(name)
  guard(name);unguard()
  a.add('sp','sp',-64);a.sw('ra',60,'sp')
  for address,offset,width in [(0x800FDC14,0,1),(0x800FDC18,4,4),(0x801598AC,8,1)]+[(0x80159B80+i,12+4*i,1)for i in range(7)]:
   read(address,width=width);a.sw('t0',offset,'sp')
  ctx=extra+(20 if op in (13,14) else 12)
  read(ctx);write(0x800FDC14,'t0',1)
  if op in (9,10):read(extra+16);write(0x800FDC18,'t0')
  cfg=gauge_config if op in (13,14) else number_config
  for address,value in [(0x801598AC,cfg[0])]+[(0x80159B80+i,v)for i,v in enumerate(cfg[1:])]:a.li('t0',value);write(address,'t0',1)
  a.call(native);a.sw('v0',44,'sp');read(0x800FDC14,width=1);write(ctx,'t0')
  if op in (9,10):read(0x800FDC18);write(extra+16,'t0')
  for address,offset,width in [(0x800FDC14,0,1),(0x800FDC18,4,4),(0x801598AC,8,1)]+[(0x80159B80+i,12+4*i,1)for i in range(7)]:
   a.load('t0',offset,'sp');write(address,'t0',width)
  a.load('v0',44,'sp');a.load('ra',60,'sp');a.add('sp','sp',64);a.jr('ra')
  a.label(name+'_fallback');unguard();a.jump(native)
 # Original F FA44 (800620FC) adds the raw signed16 operand; renderer
 # 8005B7B8..CC uses sll16/sra19 for task flag4, hence eighth-pixel units.
 # NEW positions are 8.8 fixed.
 # Convert signed16 delta by 256/8=32, not 256/16=16 (v014 overlap bug).
 # 7C/1F is never interpreted outside the owned script range.
 a.label('move');guard('move');unguard()
 for off,field in ((0,0x14),(2,0x18)):
  a.load('t0',off,'a1',1);a.load('t1',off+1,'a1',1);a.shift(0,'t1','t1',8);a.rr(37,'t0','t0','t1','or');a.shift(0,'t0','t0',16);a.shift(3,'t0','t0',11)
  a.load('t1',field,'a0');a.rr(33,'t1','t1','t0','addu');a.sw('t1',field,'a0')
 a.add('v0','a1',4);a.jr('ra');a.label('move_fallback');unguard();a.jump(move_native)
 blob=a.finish();return blob,a,script,sa,dict(state=state,extra=extra,pool=pool,scripts=scripts,hook_entries={op:a.labels['native_'+str(op)]for op in NATIVE}|{31:a.labels['move']})


def integrated_components(base,core,legacy,*,palette_show,palette_hide,extra=0x80281000):
 """Append task+script extent; retain old sequencer validator via word edits."""
 import skip_component_layout as layout
 c=legacy['components']
 args=dict(base=base,state=layout.ADDR['task'],extra=extra,scripts=0x8027f000,scripts_end=0x80280000,
           lease_state=layout.ADDR['lease'],pool=layout.ADDR['pool'],palette_show=palette_show,palette_hide=palette_hide)
 preliminary=generate(**args)
 args['scripts']=(base+len(preliminary[0])+15)&~15;args['scripts_end']=0x80280000
 blob,a,script,sa,metadata=generate(**args)
 out=blob+bytes(args['scripts']-base-len(blob))+script
 x=c['event_sequence']
 replacement,_,_=sequencer(a.labels['start'],a.labels['poll'],c['presentation_master']['labels']['fence'],
     base=x['base'],state=layout.ADDR['sequence'],plan=layout.ADDR['plan'],seal=layout.ADDR['seal'],end=layout.END,submission_barrier=True)
 off=x['base']-layout.CODE;original=core[off:off+x['bytes']]
 need(len(original)==len(replacement),'same-sized original sequencer')
 edits=[]
 for i in range(0,len(original),4):
  before=struct.unpack_from('<I',original,i)[0];after=struct.unpack_from('<I',replacement,i)[0]
  if before!=after:edits.append((x['base']+i,before,after))
 hooks=[(TABLE+op*4,NATIVE.get(op,0x800f5b6c),entry)for op,entry in metadata['hook_entries'].items()]
 return out,dict(base=base,bytes=len(out),core_edits=edits,boot_hooks=hooks,entries=dict(a.labels),
      script_labels=dict(sa.labels),state=layout.ADDR['task'],extra=extra,extra_bytes=24,
      semantic='F06 combined side; zero damage number only; MISS only; original result commit unchanged')
