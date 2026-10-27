# SPDX-License-Identifier: MIT
"""UNLINKED MIPS one-shot route token. Resource callbacks are obligations.
No production hook/layout/media. Only observe may write native CONDITION bit0.
Caller must call mint only on fully restored successful display terminal, and
reset on cancel/newprompt/newadmission/root/restore. Cold init zeros128B.
Resource capture/check(a0=state)->v0 exactly1, trusted callee ABI; no VM/context
changes allowed. root_field must be explicit8007253C original script-table base,
not sole VM-owner proof: root/restore generations and reset remain required.
Capture failure reserves lastGEN/SEQ conservatively, disallowing retry mint.
Resource callbacks remain MOCK in tests, not GPU proof.
"""
import struct
from resident_loader import Asm,need
from postcommit_join_model import route_path,MINT_TAILS,COMMIT,TARGET
from skip_core import IP,OPCODE,DEPTH,STACK,OVERLAY,CONDITION
import skip_single_press_v2 as old
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ
VALID,GEN,SEQ,ROOT,ROUTE,PLEN,NEXT,LAST,LASTGEN,LASTSEQ,SEEN,BUSY=range(0,48,4)
ABORT=48
PREFIX,SIZE=64,128
SAVED=['at','v1','a0','a1','a2','a3']+[f't{i}'for i in range(10)]+['ra']
ROUTES=('player_165B3','player_171CD','counter')
SCRIPT=0x8011779C
PREIMAGE=bytes.fromhex('3d008b010092050005c1040e010000')

def graph(route):
    paths=[route_path(route,i)for i in (0,1)] if route=='player_171CD' else [route_path(route)]
    nodes=[]
    for path in paths:
        for node in path:
            if node not in nodes:nodes.append(node)
    edges=[0]*len(nodes)
    for path in paths:
        for x,y in zip(path,path[1:]):edges[nodes.index(x)]|=1<<nodes.index(y)
    need(len(nodes)<32,'one-word graph');return tuple(nodes),tuple(edges)

def generate(base,state,resource_capture,resource_check,*,root_field,ready_address=None):
    for p in(base,state,resource_capture,resource_check):need(type(p)is int and p%4==0 and 0x80200000<=p<0x80800000,'owned address')
    need(root_field%4==0 and 0x80030000<=root_field<0x80200000,'explicit original VM root field')
    need(state+SIZE<=0x80800000,'statebound')
    if ready_address is not None:
        need(ready_address%4==0 and 0x80200000<=ready_address<0x80800000 and not state<=ready_address<state+SIZE,'ready ownership')
    need(not(state<old.STATE_END and old.STATE<state+SIZE),'receipt state alias')
    a=Asm(base)
    def read(p,r='t0'):a.li('t7',p);a.load(r,0,'t7')
    def write(p,r):a.li('t7',p);a.sw(r,0,'t7')
    def eq(p,v,label='clear'):read(p);a.ck('t0',v,label)
    def save(name):
        a.label(name);a.add('sp','sp',-80)
        for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
    def preimage():
        for off in range(0,12,4):eq(SCRIPT+off,struct.unpack_from('<I',PREIMAGE,off)[0])
        for off in range(12,len(PREIMAGE)):
            a.li('t7',SCRIPT+off);a.load('t0',0,'t7',1);a.ck('t0',PREIMAGE[off],'clear')
    def owner():
        eq(OVERLAY,1)
        if ready_address is not None:eq(ready_address,1)
        for src,dst in ((old.STATE+old.GEN,state+GEN),(old.STATE+BRIDGE_REQUEST_SEQ,state+SEQ),(root_field,state+ROOT)):
            read(src,'t0');read(dst,'t1');a.b(5,'t0','t1','clear')
    save('reset');write(state+VALID,'zero');a.li('t0',1);write(state+ABORT,'t0');a.jump('no')
    save('mint');read(state+BUSY);a.b(5,'t0','zero','no');write(state+VALID,'zero')
    preimage()
    if ready_address is not None:eq(ready_address,1)
    eq(IP,0x80074046);eq(OPCODE,0x93);eq(OVERLAY,1);eq(old.STATE+old.VALID,1);eq(old.STATE+old.STAGE,3)
    read(old.STATE+old.GEN,'t0');read(old.STATE+old.REQUEST_GEN,'t1');a.b(5,'t0','t1','clear');write(state+GEN,'t0')
    read(old.STATE+BRIDGE_REQUEST_SEQ);a.b(4,'t0','zero','clear');write(state+SEQ,'t0')
    read(root_field);a.b(4,'t0','zero','clear');write(state+ROOT,'t0')
    read(state+SEEN);a.b(4,'t0','zero','fresh_owner')
    read(state+GEN,'t0');read(state+LASTGEN,'t1');a.b(5,'t0','t1','fresh_owner')
    read(state+SEQ,'t0');read(state+LASTSEQ,'t1');a.b(4,'t0','t1','clear')
    a.label('fresh_owner');read(DEPTH,'t2');a.add('t0','t2',-1);a.i(11,'t0','t0',16,'sltiu');a.b(4,'t0','zero','clear')
    read(old.STATE+old.ANCHOR_DEPTH,'t0');a.b(5,'t0','t2','clear')
    read(old.STATE+old.CAP_DEPTH,'t0');a.add('t0','t0',1);a.b(5,'t0','t2','clear')
    a.li('t3',STACK);a.li('t4',old.STATE+old.PREFIX);a.label('receipt_prefix')
    a.load('t0',0,'t3');a.load('t1',0,'t4');a.b(5,'t0','t1','clear')
    a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero','receipt_prefix')
    # t3 now end of actual VM stack; exact full suffix selects one route.
    read(old.STATE+old.KIND);a.li('t1',old.COUNTER);a.b(4,'t0','t1','counter')
    a.ck('t0',old.PLAYER,'clear');a.load('t0',-4,'t3');a.ck('t0',0x80117340,'clear')
    read(DEPTH,'t2');a.i(11,'t0','t2',2,'sltiu');a.b(5,'t0','zero','clear')
    a.load('t0',-8,'t3');a.li('t1',0x801165B3);a.b(4,'t0','t1','normal')
    a.ck('t0',0x801171CD,'clear');a.i(11,'t0','t2',3,'sltiu');a.b(5,'t0','zero','clear')
    a.load('t0',-12,'t3');a.ck('t0',0x801165A2,'clear');a.li('t0',2);a.add('t2','t2',-3);a.jump('route_ready')
    a.label('normal');a.li('t0',1);a.add('t2','t2',-2);a.jump('route_ready')
    a.label('counter');a.load('t0',-4,'t3');a.ck('t0',0x80116F99,'clear');read(DEPTH,'t2');a.add('t2','t2',-1);a.li('t0',3)
    a.label('route_ready');write(state+ROUTE,'t0');write(state+PLEN,'t2')
    a.li('t3',STACK);a.li('t4',state+PREFIX);a.b(4,'t2','zero','captured_prefix')
    a.label('copy_prefix');a.load('t0',0,'t3');a.sw('t0',0,'t4');a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero','copy_prefix')
    a.label('captured_prefix');write(state+ABORT,'zero');a.li('t0',1);write(state+SEEN,'t0');write(state+BUSY,'t0');write(state+NEXT,'t0')
    a.li('t0',-1);write(state+LAST,'t0')
    for src,dst in((GEN,LASTGEN),(SEQ,LASTSEQ)):read(state+src);write(state+dst,'t0')
    a.li('a0',state);a.call(resource_capture);write(state+BUSY,'zero');a.ck('v0',1,'clear');eq(state+ABORT,0);owner()
    a.li('t0',1);write(state+VALID,'t0');a.jump('yes')
    save('observe');read(state+BUSY);a.b(5,'t0','zero','no');read(state+VALID);a.b(4,'t0','zero','no');a.ck('t0',1,'clear');owner()
    read(state+PLEN,'t2');a.i(11,'t0','t2',16,'sltiu');a.b(4,'t0','zero','clear')
    read(DEPTH,'t3');a.i(11,'t0','t3',17,'sltiu');a.b(4,'t0','zero','clear');a.rr(43,'t0','t3','t2','sltu');a.b(5,'t0','zero','clear')
    a.li('t3',STACK);a.li('t4',state+PREFIX);a.b(4,'t2','zero','prefix_good')
    a.label('check_prefix');a.load('t0',0,'t3');a.load('t1',0,'t4');a.b(5,'t0','t1','clear')
    a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero','check_prefix')
    a.label('prefix_good');read(state+ROUTE)
    for i,route in enumerate(ROUTES,1):a.li('t1',i);a.b(4,'t0','t1','table_'+str(i))
    a.jump('clear')
    for i,route in enumerate(ROUTES,1):
        a.label('table_'+str(i));a.addr('t6','nodes_'+str(i));a.li('t5',len(graph(route)[0]));a.jump('scan_begin')
    a.label('scan_begin');a.li('t9',0)
    a.label('scan');a.load('t0',0,'t6');read(OPCODE,'t1');a.b(5,'t0','t1','next_node')
    a.load('t0',4,'t6');read(IP,'t1');a.b(5,'t0','t1','next_node')
    a.load('t2',8,'t6');read(state+PLEN,'t0');a.rr(33,'t1','t0','t2','addu');read(DEPTH,'t3');a.b(5,'t1','t3','next_node')
    a.shift(0,'t0','t0',2);a.li('t3',STACK);a.rr(33,'t3','t3','t0','addu');a.add('t4','t6',12);a.b(4,'t2','zero','node_found')
    a.label('tail');a.load('t0',0,'t3');a.load('t1',0,'t4');a.b(5,'t0','t1','next_node')
    a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero','tail')
    a.label('node_found');read(state+LAST);a.b(5,'t0','t9','transition')
    a.load('t0',28,'t6');a.ck('t0',1,'no');a.jump('clear') # same commit rejects, otherspending
    a.label('transition');a.li('t0',1);a.rr(4,'t1','t9','t0','sllv');read(state+NEXT,'t0');a.rr(36,'t0','t0','t1','and');a.b(4,'t0','zero','clear')
    write(state+LAST,'t9');a.load('t0',24,'t6');write(state+NEXT,'t0')
    a.load('t0',28,'t6');a.li('t1',2);a.b(5,'t0','t1','no')
    preimage();write(state+VALID,'zero');write(state+ABORT,'zero');a.li('t0',1);write(state+BUSY,'t0');a.li('a0',state);a.call(resource_check);write(state+BUSY,'zero');a.ck('v0',1,'no');eq(state+ABORT,0);owner()
    read(CONDITION);a.li('t1',0xFFFFFFFE);a.rr(36,'t0','t0','t1','and');write(CONDITION,'t0');a.jump('yes')
    a.label('next_node');a.add('t6','t6',32);a.add('t9','t9',1);a.b(5,'t9','t5','scan');a.jump('clear')
    a.label('clear');write(state+VALID,'zero')
    a.label('no');a.li('v0',0);a.jump('return')
    a.label('yes');a.li('v0',1)
    a.label('return')
    for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
    a.add('sp','sp',80);a.jr('ra')
    a.label('tables')
    for i,route in enumerate(ROUTES,1):
        a.label('nodes_'+str(i));nodes,edges=graph(route)
        for node,mask in zip(nodes,edges):
            op,ip,tail=node;flag=1 if (op,ip)==COMMIT else 2 if (op,ip)==TARGET else 0
            for word in(op,ip,len(tail),*(tail+(0,)*(3-len(tail))),mask,flag):a.emit(word,'readonly graph')
    a.label('end');raw=a.finish();need(base+len(raw)<=0x80800000 and not(base<state+SIZE and state<base+len(raw)),'code/state overlap')
    need(not any(base<=p<base+len(raw)or state<=p<state+SIZE for p in(resource_capture,resource_check)),'callback alias')
    need(not(base<old.STATE_END and old.STATE<base+len(raw)),'code/receipt alias')
    if ready_address is not None:need(not base<=ready_address<base+len(raw),'ready/code alias')
    return raw,a
