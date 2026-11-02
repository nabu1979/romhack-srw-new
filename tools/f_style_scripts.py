# SPDX-License-Identifier: MIT
"""Translated F06 MAP_EFF 12BA/1521 choreography, not live timing evidence.

The owned 7C handlers supply separate numeric/gauge contexts. Operand 7C/1F
is an owned fixed-point displacement adapter (F units 1/8 pixel). Native
script waits remain waits, never described as measured display frames.
"""
from map_display_scripts import Script
BOUNCE=(-0x30,-0x28,-0x18,0x18,0x28,0x30,-0x28,-0x18,0x18,0x28)
NUMBER_CONFIG=(1,0,0xb2,1,0xd2,0,1,0)
GAUGE_CONFIG=(0x38,0,0x78,1,0,2,8,0)

def generate(base,end,number_config=NUMBER_CONFIG,gauge_config=GAUGE_CONFIG):
 s=Script(base)
 def move(dx,dy):s.emit('F eighth-pixel displacement',0x7c,0x1f,dx&255,(dx>>8)&255,dy&255,(dy>>8)&255)
 # F normal root is (+7,+7) from actor sprite left; NEW native is (+8,+8).
 # Apply (-1,-1) once per root, never once per linked child.
 def spawn(name):s.relative('linked child',(0x18,),name,(0x80,0xff))
 def wait(n):s.emit('native wait',1,n,0)
 for name,config in [('number',number_config),('gauge',gauge_config),('miss',number_config)]:
  s.label('main_'+name);s.emit('clear ready',0x2b,5,0,0)
  s.emit('display config',0x2b,0x0d,*config)
  s.relative('allocate task',(0x2b,1,0x80),name,(0,0,0xff,0x21),3)
  s.emit('unused native call return',8)
 s.label('number');move(-8,-8);s.emit('mapping',0x2b,0);s.emit('frame0',0xf4,0,0);s.emit('layer',0xf7,0x33)
 s.emit('init digit counters',0x7c,9,0,0x7c,9,1);s.emit('clear signals0/1',0x72,0,0x72,1)
 move(0,0x50)
 s.label('spawn_digit');spawn('digit');wait(5);s.emit('counter0--',0x7c,5,0,0xff);move(0x40,0)
 s.relative('loop digits',(0x7c,0x0b,0x80),'spawn_digit',origin_offset=3)
 s.emit('wait consume child signal1',0x71,0x81);s.emit('complete signal0/retire gauge signal2',0x72,0x80,0x72,0x82,0xff)
 s.label('digit');s.emit('detach',0xea);s.emit('mapping',0x2b,0);s.emit('frame0',0xf4,0,0);s.emit('visible',0xf0)
 s.emit('first number wait1',0x7c,0x0a,0,1)
 for dy in BOUNCE:move(0,dy);s.emit('number wait1',0x7c,0x0a,0,1)
 s.emit('counter1--',0x7c,5,1,0xff)
 s.label('wait_digits');s.emit('number wait1',0x7c,0x0a,0,1)
 s.relative('until other digits finish',(0x7c,0x0b,0x81),'wait_digits',origin_offset=3)
 s.emit('hold30',0x7c,0x0a,0,30);s.emit('child signal1/retire',0x72,0x81,0xff)
 s.label('gauge');move(-8,-8);s.emit('mapping/frame0/layer',0x2b,0,0xf4,0,0,0xf7,0x33)
 s.emit('gauge counter2 init',0x7c,0x0d,2);move(0,0x80)
 s.emit('initial palette',0x7c,0x0e);s.emit('clear bits1/2',0x72,1,0x72,2)
 for i in range(5):spawn('gauge_piece'+str(i))
 wait(3);s.emit('gauge live signal1',0x72,0x81)
 s.relative('zero delta skips loop',(0x7c,0x0b,2),'gauge_wait',origin_offset=3)
 s.label('gauge_step');s.emit('counter2--',0x7c,5,2,0xff);wait(1);s.emit('palette step',0x7c,0x0e)
 s.relative('while gauge steps',(0x7c,0x0b,0x82),'gauge_step',origin_offset=3)
 s.label('gauge_wait');wait(1)
 # 73 conditional signal branch does not consume the bit shared by five children.
 s.relative('until digit signal2',(0x73,2),'gauge_wait',origin_offset=2)
 s.emit('retire root',0xff)
 for i,dx in enumerate((0,0x60,0xa0,0xe0,0x120)):
  s.label('gauge_piece'+str(i));s.emit('mapping/frame/layer',0x2b,0,0xf4,65+i,0,0xf7,0x33)
  move(dx,0);s.emit('visible',0xf0);s.label('piece_wait'+str(i));wait(1)
  s.relative('until digit signal2',(0x73,2),'piece_wait'+str(i),origin_offset=2)
  s.emit('retire piece',0xff)
 s.label('miss');move(-8,-8);s.emit('mapping/frame127/layer',0x2b,0,0xf4,127,0,0xf7,0x33,0xf0)
 wait(45);s.emit('miss done',0x72,0x80,0xff);s.emit('lookahead',0)
 blob=s.finish()
 if base&3 or base+len(blob)>end:raise ValueError('owned scripts capacity')
 return blob,s
