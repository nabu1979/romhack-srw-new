# SPDX-License-Identifier: MIT
"""Exact scatter image at declared addresses + native caller/read boundary.
CD primitives/MMIO service remain explicit models, not physical I/O evidence.
"""
import unittest
import skip_cache_extension as ext
import test_bom_native_cache_boundary as boundary
from native_mips import words
import bom_raw_cache as cache
boundary.GS=ext.GUARD;boundary.CS=ext.CACHE

class ExtensionBoundaryTests(boundary.NativeBoundaryTests):
 def machine(self,cached):
  boundary.GS=0x80420000;boundary.CS=0x80420100
  try:m,_,_=super().machine(False)
  finally:boundary.GS=ext.GUARD;boundary.CS=ext.CACHE
  image,manifest=ext.generate()
  for addr,data in ((0x80200000,image[:65536]),(ext.BASE,image[65536:])):
   m.code.update(words(data,addr));m.memory.update({addr+i:v for i,v in enumerate(data)})
  for p in range(ext.META,ext.END,4):m.put(p,0)
  # Base fixture's known GEN/MAPepoch intentionally remains unchanged.
  target=manifest['extension_components']['bom_raw_cache']['labels']['entry']
  if cached:m.code[ext.BOM_SITE]=0x0c000000|((target>>2)&0x3ffffff)
  return m,None,None

if __name__=='__main__':
 # Reuse the original comparison's assertions at actual declared metadata addresses.
 boundary.GS=ext.GUARD;boundary.CS=ext.CACHE
 unittest.main()
