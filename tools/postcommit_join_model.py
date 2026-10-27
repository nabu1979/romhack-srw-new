# SPDX-License-Identifier: MIT
"""Pure-Python design reference; NOT a ROM hook, native execution or GPU proof.

Route facts: private NATIVE_POSTCOMMIT_PATHS.json,14 native synthetic traces,
Canonical route-facts SHA256 (metadata excluded):
12c08bae6a08203b0a902cebedc88dcb94fdad5a68257a499d7c7eda45aaa214.
Only their pre-target, helper-free paths are represented. Resource predicate is
an injected MOCK obligation: no actual asset/VRAM/arena validation here.
Trusted dispatch observations must precede unmodified original instructions.
Observing commit dispatch is NOT itself completion; its exact next8B is needed.
"""
from dataclasses import dataclass

MINT_TAILS={
 'player_165B3':(0x801165B3,0x80117340),
 'player_171CD':(0x801165A2,0x801171CD,0x80117340),
 'counter':(0x80116F99,),
}
COMMIT=(0x3D,0x8011779D)
TARGET=(0x92,0x801177A2)
INVALIDATIONS=frozenset(('cancel','root','restore','new_prompt','new_admission','unknown_child'))

def route_path(route,decision=0):
    """(opcode, operandIP, relative stack tail), stopping at target92."""
    tail=MINT_TAILS[route]
    path=[(8,0x80074049,tail)]
    if route=='counter':
        path += [(0x20,0x80116F9A,()),(0x0F,0x80116F9D,()),(5,0x80116FA0,())]
        common=(0x80116FA2,)
    else:
        outer=tail[:-1]
        path += [(0x0F,0x80117341,outer),(0x11,0x80117344,outer),(8,0x80117346,outer)]
        if route=='player_165B3':path += [(0x12,0x801165B4,())]
        else:
            if decision not in range(5):raise ValueError('known native decision0..4')
            one=(0x801165A2,)
            path += [(0x12,0x801171CE,one),(0x50,0x801171D5,one),(0x2A,0x801171D7,one)]
            if decision==1:path += [(0x53,0x801171E4,one)]
            path += [(0x11,0x801171E7,one),(8,0x801171E9,one),(0x12,0x801165A3,())]
        path += [(5,0x80116E38,())];common=(0x80116E3A,)
    path += [(op,ip,common)for op,ip in ((0x3D,0x80117795),(0x8B,0x80117797),
        (0x92,0x8011779A),COMMIT,(0x8B,0x8011779F),TARGET)]
    return tuple(path)

@dataclass(frozen=True)
class Owner:
    gen:int
    seq:int
    root:int
    overlay:int

@dataclass(frozen=True)
class Seal:
    owner:Owner
    route:str
    prefix:tuple
    resources:bytes

class JoinModel:
    def __init__(self):
        self.seal=None;self.candidates=();self.last=None;self.used=set();self.reason='cold'
    def clear(self,reason):
        self.seal=None;self.candidates=();self.last=None;self.reason=reason
    def event(self,name):
        if name not in INVALIDATIONS:raise ValueError('explicit invalidation only')
        self.clear(name)
    def mint(self,*,success_terminal,owner,route,stack,resources=b''):
        """Call only after actual successful display/full restoration; bool is fixture input."""
        self.clear('new mint')
        if (success_terminal is not True or route not in MINT_TAILS or owner.overlay!=1
            or not 0<=owner.gen<=0xFFFFFFFF or not 0<owner.seq<=0xFFFFFFFF
            or not 0<owner.root<=0xFFFFFFFF or owner in self.used):return False
        stack=tuple(stack);tail=MINT_TAILS[route]
        if not len(tail)<=len(stack)<=16 or stack[-len(tail):]!=tail:return False
        if any(type(p)is not int or not 0<=p<=0xFFFFFFFF for p in stack):return False
        prefix=stack[:-len(tail)]
        self.seal=Seal(owner,route,prefix,bytes(resources));self.used.add(owner)
        paths=(route_path(route,0),route_path(route,1)) if route=='player_171CD' else (route_path(route),)
        self.candidates=tuple((path,0)for path in paths);self.reason='minted';return True
    def observe(self,*,owner,opcode,ip,depth,stack,condition,resource_guard):
        """Return unmodified uint32 condition except single authenticated target bit0.

        resource_guard(Seal)->bool is MOCK, called only at target after exact
        observed commit/8B ordering; false/exception consumes without override.
        """
        if type(condition)is not int or not 0<=condition<=0xFFFFFFFF:raise ValueError('uint32 condition')
        if self.seal is None:return condition
        stack=tuple(stack);seal=self.seal
        if (owner!=seal.owner or depth!=len(stack) or not 0<=depth<=16
            or stack[:len(seal.prefix)]!=seal.prefix):
            self.clear('owner/depth/prefix mismatch');return condition
        node=(opcode,ip,stack[len(seal.prefix):])
        if node==self.last:
            if (opcode,ip)==COMMIT:self.clear('duplicate commit dispatch')
            return condition
        matching=tuple((path,index+1)for path,index in self.candidates if index<len(path)and path[index]==node)
        if not matching:self.clear('unknown route/transition');return condition
        self.candidates=matching;self.last=node
        if (opcode,ip)!=TARGET:return condition
        if not all(index==len(path)for path,index in matching):
            self.clear('target without complete path');return condition
        # Clear before invoking arbitrary predicate: reentry cannot reuse token.
        self.clear('consumed')
        try:passed=resource_guard(seal) is True
        except Exception:passed=False
        return condition&0xFFFFFFFE if passed else condition
