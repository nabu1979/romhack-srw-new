# SPDX-License-Identifier: MIT
"""Exact A200_2FF three identical-frame entry32 two-color repair; no recompression/geometry change.
Source/decoded identities and all bytes outside twelve literals are immutable.
This contract is not a claim of exhaustive in-game screen coverage.
"""
import struct
from resident_loader import need, sha
from lzb import decode
NAME='BTT/A200_2FF.BIN'
SIZE=1361920
SOURCE_SHA='d24f21fae7930e6cb96fcca267721482a21c7a5c0368b39d873e62639305130a'
TARGET_SHA='6e161202c683fde83158b251aff3c67348ae2a63ced0dc6c5dcbd25dd7e0597a'
OFFSETS,LENGTH=(0x2A800,0x103800,0x13D000),0x81
OFFSET=OFFSETS[0]
PACKED_SHA='ead8fefc84cfac55c692686f27c1936027705b1e4533afb7e131ac7c103809c4'
DECODED_SHA='fabe288695805115dbf97aa114e6d57c5e8abbf007044fd97d69ae9d0034ec63'
NEW_DECODED_SHA='ac83622018f77df13ae9e4d1f5576c237972df7106a766b270b3fe145dd2c296'
LITERALS=((0x10,0x52,0xE6),(0x11,0x82,0xA0),(0x13,0x4A,0x84),(0x14,0x81,0x94))

def build(source):
 need(len(source)==SIZE and sha(source)==SOURCE_SHA,'exact original battle archive')
 out=bytearray(source)
 for offset in OFFSETS:
  packed=source[offset:offset+LENGTH];need(sha(packed)==PACKED_SHA,'exact identical-frame entry32 packed source')
  before=decode(packed).data;need(len(before)==2048 and sha(before)==DECODED_SHA,'full entry32 decoded source')
  for at,old,new in LITERALS:
   need(out[offset+at]==old,'literal preimage');out[offset+at]=new
  after=decode(bytes(out[offset:offset+LENGTH])).data
  expected=bytearray(before);need(struct.unpack_from('<2H',before,14)==(0x8252,0x814A),'native panel gold colors')
  struct.pack_into('<2H',expected,14,0xA0E6,0x9484)
  need(after==expected and sha(after)==NEW_DECODED_SHA,'only palette indices7/8 differ after decoder')
 out=bytes(out)
 need(sha(out)==TARGET_SHA,'exact complete modified archive')
 return out,dict(schema='new-battle-panel-entry32-palette-v1',file=NAME,bytes=SIZE,
   source_sha256=SOURCE_SHA,target_sha256=TARGET_SHA,entry=32,animation_roots=[0,5,6],packed_offsets=list(OFFSETS),packed_bytes_each=LENGTH,
   decoded_bytes=2048,decoded_source_sha256=DECODED_SHA,decoded_target_sha256=NEW_DECODED_SHA,
   changed_packed_offsets=[o+x[0]for o in OFFSETS for x in LITERALS],changed_decoded_offsets=[14,15,16,17],
   all_other_archive_bytes_unchanged=True,recompressed=False)

def validate(source,target):
 expected,report=build(source);need(target==expected,'only reviewed battle palette literals');return report
