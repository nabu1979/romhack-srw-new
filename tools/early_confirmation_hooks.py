# SPDX-License-Identifier: MIT
"""Unintegrated adapters; preserve native wait calls and original return ABI.
No BIOS pad call, IRQ registration, audio completion or SE is generated.
"""
from resident_loader import Asm,need
from skip_core import IP,OPCODE
import mapped_final_prompt_adapter as adapter
import early_confirmation_owner as own
from map_postdecode_hook import PATCH,READY as READY_OFF
PRECALLS={'frame':(0x80031FB4,0x800DCCFC),'cd_outer':(0x8004C610,0x8004A84C),
 'cd_inner':(0x8004C700,0x8004C02C)}
POSTDECODE=(0x800BE860,0x800322F4)
REGS=['at','v0','v1','a0','a1','a2','a3']+[f't{i}'for i in range(10)]+['ra']
FRAME=96;HI=72;LO=76

def generate(base,*,owner,owner_state,installed,legacy_ready,legacy_player,legacy_bridges,adapter_state):
 a=Asm(base)
 def save():
  a.add('sp','sp',-FRAME)
  for i,r in enumerate(REGS):a.sw(r,4*i,'sp')
  a.emit((8<<11)|16,'mfhi t0');a.sw('t0',HI,'sp');a.emit((8<<11)|18,'mflo t0');a.sw('t0',LO,'sp')
 def restore():
  a.load('t0',HI,'sp');a.emit((8<<21)|17,'mthi t0');a.load('t0',LO,'sp');a.emit((8<<21)|19,'mtlo t0')
  for i,r in enumerate(REGS):a.load(r,4*i,'sp')
  a.add('sp','sp',FRAME)
 def read(p,r='t0'):a.li('t9',p);a.load(r,0,'t9')
 def write(p,r):a.li('t9',p);a.sw(r,0,'t9')
 def pre(name,service,target):
  a.label(name);a.add('sp','sp',-16);a.sw('ra',12,'sp');a.call(service)
  a.load('ra',12,'sp');a.add('sp','sp',16);a.jump(target)
 for name,(_,target)in PRECALLS.items():pre(name,'sample_service',target)
 for name in('dispatch','root','restore'):pre(name,'observe_service'if name=='dispatch'else'reset_service',legacy_bridges[name])
 for name,target in [('sample_service',owner['sample']),('observe_service',owner['observe']),('reset_service',owner['reset'])]:
  a.label(name);save();a.call(target);restore();a.jr('ra')
 a.label('postdecode');a.add('sp','sp',-16);a.sw('ra',12,'sp');a.call(POSTDECODE[1]);a.call('install_service');a.load('ra',12,'sp');a.add('sp','sp',16);a.jr('ra')
 a.label('install_service');save();write(installed,'zero')
 read(legacy_ready);a.ck('t0',1,'install_done');read(PATCH);a.ck('t0',0x08000000|((legacy_player>>2)&0x3FFFFFF),'install_done')
 read(PATCH+4);a.b(5,'t0','zero','install_done')
 # Player destination is generated after this service, resolve through label.
 a.addr('t0','player');a.shift(2,'t0','t0',2);a.li('t1',0x03FFFFFF);a.rr(36,'t0','t0','t1','and');a.li('t1',0x08000000);a.rr(37,'t0','t0','t1','or');write(PATCH,'t0')
 a.call(0x8005748C);a.li('t0',1);write(installed,'t0')
 a.label('install_done');restore();a.jr('ra')
 a.label('player');save();a.ck('a2',1,'player_fallback');read(legacy_ready);a.ck('t0',1,'player_fallback')
 a.call(owner['consume']);a.b(4,'v0','zero','player_fallback')
 a.li('t0',0x80);a.b(4,'v0','t0','square');a.li('t0',0x20);a.b(4,'v0','t0','normal');a.ck('v0',0x40,'player_fallback')
 a.label('normal')
 for off in(adapter.EVENT,adapter.ARMED,adapter.KIND,adapter.COUNT):write(adapter_state+off,'zero')
 a.sw('v0',4*REGS.index('a0'),'sp');a.jump('player_native')
 a.label('square')
 read(owner_state+own.GEN);write(adapter_state+adapter.OWNER_GEN,'t0')
 read(owner_state+own.COUNT,'t2');write(adapter_state+adapter.COUNT,'t2')
 a.li('t3',owner_state+own.PREFIX);a.li('t4',adapter_state+adapter.PREFIX)
 a.label('copy_prefix');a.load('t0',0,'t3');a.sw('t0',0,'t4');a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero','copy_prefix')
 write(adapter_state+adapter.ARMED,'zero');a.li('t0',adapter.PLAYER);write(adapter_state+adapter.KIND,'t0');write(adapter_state+adapter.EVENT,'t0')
 a.li('t0',0xA0);a.sw('t0',4*REGS.index('a0'),'sp')
 a.label('player_native');restore()
 a.fix.append((len(a.rows),'player_mode_skip','branch'));a.emit(0x10400000,'beq v0,zero,native_mode_skip');a.emit(0x30820020,'andi v0,a0,20 native delay')
 a.jump(0x801381D4);a.label('player_mode_skip');a.jump(0x801381F0)
 a.label('player_fallback');restore();a.jump(legacy_player)
 blob=a.finish();need(base+len(blob)<=0x80800000,'hook component bound');return blob,a
