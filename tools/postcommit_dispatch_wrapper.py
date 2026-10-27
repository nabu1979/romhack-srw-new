# SPDX-License-Identifier: MIT
"""Extra owner observation around already installed VM hooks, not new VM logic.

No original instruction is skipped: each entry tail-jumps the existing bridge.
Only called owner helpers may alter CONDITION at the authenticated target.
"""
from resident_loader import Asm
SAVED=['at','v0','v1','a0','a1','a2','a3']+[f't{i}'for i in range(10)]+['ra']

def generate(base,*,observe,reset,resource_clear,bridge,asset_cache_reset=None):
    if set(bridge)!={'dispatch','root','restore'}:raise ValueError('exact original bridge entries')
    ptrs=(base,observe,reset,resource_clear,*bridge.values())+(()if asset_cache_reset is None else(asset_cache_reset,))
    if any(type(p)is not int or p&3 or not 0x80200000<=p<0x80800000 for p in ptrs):raise ValueError('explicit aligned code')
    a=Asm(base)
    for name in ('dispatch','root','restore'):
        a.label(name);a.add('sp','sp',-80)
        for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
        a.call(observe if name=='dispatch' else reset)
        if name!='dispatch':
            a.call(resource_clear)
            if asset_cache_reset is not None:a.call(asset_cache_reset)
        for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
        a.add('sp','sp',80);a.jump(bridge[name])
    blob=a.finish()
    if base+len(blob)>0x80800000 or any(base<=p<base+len(blob)for p in ptrs[1:]):raise ValueError('callback alias')
    return blob,a
