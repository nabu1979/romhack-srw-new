# SPDX-License-Identifier: MIT
"""Self-authored native-VM display scripts, not an installed presentation lease.

Caller owns/snapshots bindings, palette/VRAM, scratch, queue current and taskpool.
Prepared descriptors/metadata/texture mappings must already point at validated
owned assets. No loading/decode/arena-release/queue consumer/result HP writer.
Main script is callable only under the original VM's owned return-frame contract;
08 is native subroutine return, not an arbitrary top-level completion operation.
"""
import struct

class Script:
    def __init__(self,base):self.base=base;self.data=bytearray();self.labels={};self.rows=[];self.fix=[]
    def label(self,name):
        if name in self.labels:raise ValueError('duplicate label')
        self.labels[name]=self.base+len(self.data)
    def emit(self,name,*values):
        self.rows.append({'address':self.base+len(self.data),'operation':name,'size':len(values)})
        self.data.extend(values)
    def relative(self,name,head,label,tail=(),origin_offset=1):
        start=len(self.data);self.emit(name,*head,0,0,*tail)
        self.fix.append((start+len(head),self.base+start+origin_offset,label))
    def finish(self):
        for off,origin,label in self.fix:
            delta=self.labels[label]-origin
            if not -32768<=delta<32768:raise ValueError('relative script target range')
            struct.pack_into('<h',self.data,off,delta)
        return bytes(self.data)

NUMBER_CONFIG=(0,0,1,0,1,0,1,0) # original ordinary type55 at8011ADB8
GAUGE_CONFIG=(0x28,0,0x71,1,1,0,8,0) # original HP root8011A11A

def generate(base=0x80530000,end=0x80531000):
    if not (0x80200000<=base<end<=0x80800000) or base&3:raise ValueError('explicit highRAM script ownership')
    s=Script(base)
    s.label('main')
    # 2B01 target = subopcodeIP + signed16 +2; from full2B start it is+3.
    for label,config in (('number',NUMBER_CONFIG),('gauge',GAUGE_CONFIG),('gauge_zero',GAUGE_CONFIG)):
        s.label('main_'+label)
        s.emit('main clear ready bit0',0x2b,5,0,0)
        s.emit('main native display config',0x2b,0x0d,*config)
        s.relative('main allocate free slot80', (0x2b,1,0x80),label,(0,0,0xff,0x21),3)
        s.emit('main wait/consume ready bit0',0x7f,0x0f,0x80)
        s.emit('main native subroutine return',8)
    s.label('number')
    # Native graphics2B selects existing texture mapping; not main2B00 init.
    s.emit('graphics select existing mapping0',0x2b,0)
    s.emit('graphics sprite metadata bank0 frame0',0xf4,0,0)
    s.emit('graphics sort layer',0xf7,0x33)
    s.emit('graphics clear child ready bit1',0x72,1)
    s.emit('native number init counter0',0x7c,9,0)
    s.emit('native number init counter1',0x7c,9,1)
    s.label('spawn_digit')
    s.relative('graphics child free-slot80 linked to current', (0x18,), 'digit',(0x80,0xff))
    s.emit('graphics wait five frames',1,5,0)
    s.emit('native decrement digit counter0',0x7c,5,0,0xff)
    s.emit('graphics advance digit x',0xe5,8,0)
    s.relative('native loop while counter0 nonzero',(0x7c,0x0b,0x80),'spawn_digit',origin_offset=3)
    s.emit('graphics wait/consume child ready bit1',0x71,0x81)
    s.emit('graphics ready bit0',0x72,0x80)
    s.emit('graphics retire self/linked descendants',0xff)
    s.label('digit')
    # Retain native detach-to-world-coordinate behavior; lease tracks every
    # allocated slot, not only parent descendants, before resources are freed.
    s.emit('graphics native detach to world coordinates',0xea)
    s.emit('graphics select existing mapping0',0x2b,0)
    s.emit('graphics clear digit frame',0xf4,0,0)
    s.emit('graphics visible',0xf0)
    s.emit('native choose digit with one frame wait',0x7c,0x0a,0,1)
    s.emit('native decrement child counter1',0x7c,5,1,0xff)
    s.label('wait_digits')
    s.emit('native retain digit one frame',0x7c,0x0a,0,1)
    s.relative('native loop while counter1 nonzero',(0x7c,0x0b,0x81),'wait_digits',origin_offset=3)
    s.emit('native retain digit twenty frames',0x7c,0x0a,0,20)
    s.emit('graphics child ready bit1',0x72,0x81)
    s.emit('graphics retire digit',0xff)
    s.label('gauge')
    s.emit('graphics select existing mapping0',0x2b,0)
    s.emit('graphics metadata bank0 frame0',0xf4,0,0)
    s.emit('graphics sort layer',0xf7,0x33)
    s.emit('native gauge init counter0',0x7c,0x0d,0)
    s.emit('graphics gauge vertical offset',0xe6,16,0)
    s.emit('native initial palette gauge draw',0x7c,0x0e)
    s.emit('graphics settle two frames',1,2,0)
    s.emit('graphics visible',0xf0)
    s.label('gauge_step')
    s.emit('native decrement gauge counter0',0x7c,5,0,0xff)
    s.emit('graphics HP frame65 two frames',0xf6,0x41,2)
    s.emit('native palette gauge update',0x7c,0x0e)
    s.relative('native loop while counter0 nonzero',(0x7c,0x0b,0x80),'gauge_step',origin_offset=3)
    s.emit('graphics final hold fifteen frames',1,15,0)
    s.emit('graphics ready bit0',0x72,0x80)
    s.emit('graphics retire gauge',0xff)
    s.label('gauge_zero')
    s.emit('graphics select existing mapping0',0x2b,0)
    s.emit('graphics metadata bank0 frame0',0xf4,0,0)
    s.emit('graphics sort layer',0xf7,0x33)
    s.emit('native zero-delta gauge init counter0',0x7c,0x0d,0)
    s.emit('graphics gauge vertical offset',0xe6,16,0)
    s.emit('native unchanged palette gauge draw once',0x7c,0x0e)
    s.emit('graphics visible',0xf0)
    s.emit('graphics unchanged HP frame65 hold',0xf6,0x41,20)
    s.emit('graphics ready bit0',0x72,0x80)
    s.emit('graphics retire zero gauge',0xff)
    s.emit('nonexecuted dispatcher lookahead padding',0)
    # Append-only extension: previous number/gauge entry addresses and bytes stay
    # unchanged. Frame127 exists only in validated map_miss_asset owned copies.
    s.label('main_miss')
    s.emit('main miss clear ready bit0',0x2b,5,0,0)
    s.emit('main miss display config',0x2b,0x0d,*NUMBER_CONFIG)
    s.relative('main miss allocate free slot80',(0x2b,1,0x80),'miss',(0,0,0xff,0x21),3)
    s.emit('main miss wait/consume ready bit0',0x7f,0x0f,0x80)
    s.emit('main miss native subroutine return',8)
    s.label('miss')
    s.emit('graphics miss select existing mapping0',0x2b,0)
    s.emit('graphics miss metadata bank0 frame0',0xf4,0,0)
    s.emit('graphics miss sort layer',0xf7,0x33)
    s.emit('graphics miss center horizontally',0xe5,0xf0,0xff)
    s.emit('graphics miss above anchor',0xe6,0xf0,0xff)
    s.emit('graphics miss visible',0xf0)
    s.emit('graphics miss frame127 hold twenty frames',0xf6,0x7f,20)
    s.emit('graphics miss ready bit0',0x72,0x80)
    s.emit('graphics retire miss',0xff)
    s.emit('nonexecuted miss dispatcher lookahead padding',0)
    blob=s.finish()
    if base+len(blob)>end:raise ValueError('script capacity')
    return blob,s
