# SPDX-License-Identifier: MIT
"""Same-MAP two-battle model with exact scatter extension resident.

The existing fixture establishes sealed receipt/postdecode state and models
DMA/CLUT. Extension bytes and zero META are introduced at that declared
boundary, not loaded contiguously over legacy data. Real scatter cold-init is
covered separately by test_skip_cache_extension_wiring. This test has no BOM
request and therefore proves coexistence, not a raw cache hit or CD reduction.
"""
import hashlib,json,sys,unittest
from pathlib import Path
from unittest.mock import patch
import test_asset_cache_lifecycle as existing
from test_full_skip_lifecycle import Lifecycle,BOOT,MAP
from native_mips import words
import skip_cache_extension as extension
import skip_component_layout as layout
import skip_single_press_v2 as receipt
ROOT=Path(__file__).resolve().parents[1]
REPORT=[]

def source_hashes():
 paths={Path(m.__file__).resolve()for m in tuple(sys.modules.values())if getattr(m,'__file__',None)and str(m.__file__).endswith('.py')}
 return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(paths)if p.is_relative_to(ROOT/'tools')}

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class BomExtensionLifecycleTests(unittest.TestCase):
 def test_two_battle_display_cache_with_scatter_resident(self):
  image,meta=extension.generate();before=source_hashes();instances=[]
  class ExtendedLifecycle(Lifecycle):
   def __init__(self,*args,**kwargs):
    super().__init__(*args,**kwargs);m=self.m
    assert self.capture(layout.CODE,65536)==image[:65536]
    assert self.manifest['code_sha256']==meta['legacy_core_sha256']
    m.code.update(words(image[65536:],extension.BASE))
    m.memory.update({extension.BASE+i:b for i,b in enumerate(image[65536:])})
    for p in range(extension.META,extension.END,4):m.put(p,0)
    for name in ('root','restore'):
     address,pre=receipt.HOOKS[name]
     legacy_target=self.components['postcommit_dispatch']['labels'][name]
     assert m.code[address]==0x08000000|((legacy_target>>2)&0x3ffffff)
     m.code[address]=0x08000000|((meta[name+'_entry']>>2)&0x3ffffff)
     m.put(address,m.code[address]);m.put(address+4,0)
    assert m.code[extension.BSS_SITE]==extension.BSS_WORD
    m.code[extension.BSS_SITE]=0x0c000000|((meta['map_bss_entry']>>2)&0x3ffffff)
    m.put(extension.BSS_SITE,m.code[extension.BSS_SITE])
    # Declared completed MAP installation boundary, no fabricated CD completion.
    assert m.code[extension.BOM_SITE]==extension.BOM_WORD
    target=meta['extension_components']['bom_raw_cache']['labels']['entry']
    m.code[extension.BOM_SITE]=0x0c000000|((target>>2)&0x3ffffff)
    m.put(extension.BOM_SITE,m.code[extension.BOM_SITE])
    # Intentional arbitrary retained cache state. No BOM request is made, so
    # its validity/payload must not be consumed or rewritten by display tasks.
    m.put(extension.CACHE,1);m.put(extension.CACHE+4,0)
    for p in range(extension.PAYLOAD,extension.END,4):m.put(p,p^0x13579bdf)
    self.extension_snapshot=self.capture(extension.BASE,extension.END-extension.BASE)
    self.coexistence_runs=[];instances.append(self)
   def assert_extension_unchanged(self):
    assert self.capture(extension.BASE,extension.END-extension.BASE)==self.extension_snapshot
    assert self.m.executed.count(meta['extension_components']['bom_raw_cache']['labels']['entry'])==0
    assert not any(extension.BASE<=p<extension.END for p,n,v in self.m.writes)
   def run(self):
    result=super().run();self.assert_extension_unchanged();self.coexistence_runs.append(result);return result
  start=len(existing.REPORT)
  with patch.object(existing,'Lifecycle',ExtendedLifecycle):
   test=existing.CacheLifecycleTests('test_cold_hit_then_warm_miss_same_map_generation')
   test.test_cold_hit_then_warm_miss_same_map_generation()
  self.assertEqual(len(instances),1);f=instances[0];f.assert_extension_unchanged()
  self.assertEqual(len(f.coexistence_runs),2);self.assertEqual(before,source_hashes())
  evidence=dict(image_sha256=meta['image_sha256'],legacy_sha256=meta['legacy_core_sha256'],
    source_hashes=before,source_stable=True,extension_code_and_metadata_payload_unchanged=True,
    BOM_requests_observed=0,baseline_cases=existing.REPORT[start:],
    limits='Declared initial boundary and DMA/CLUT model; no raw BOM hit or CD I/O/speed assertion; scatter cold-init covered separately.')
  REPORT.append(evidence);print('BOM extension lifecycle',json.dumps(evidence,sort_keys=True),flush=True)

if __name__=='__main__':unittest.main()
