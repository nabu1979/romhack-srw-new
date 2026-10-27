# SPDX-License-Identifier: MIT
"""Explicit two-table target extension, not a relaxed BOOT identity allowlist.
Every byte outside two 47-row music offset/length tables must reconstruct the
exact reviewed MEM8 BOOT. Tables are metadata, never audio. Media builder must
also verify these tuples against the rebuilt native archives before delivery.
"""
import copy,struct
from resident_loader import need,sha,MEM8_SHA
SCHEMA='new-confirmed-two-bgm-table-target-v1'
TABLES=(0x800863ec,0x80086568);SIZE=47*8

def build(original_mem8,target,table_patches):
 need(sha(original_mem8)==MEM8_SHA,'reviewed original MEM8 target')
 profile=dict(schema=SCHEMA,target_sha256=sha(target),original_sha256=MEM8_SHA,patches=copy.deepcopy(table_patches))
 validate(target,profile);return profile

def validate(target,profile):
 need(profile.get('schema')==SCHEMA and profile.get('original_sha256')==MEM8_SHA,'exact music target schema')
 need(profile.get('target_sha256')==sha(target),'exact final target')
 patches=profile['patches'];need(len(patches)==2 and {p['address']for p in patches}==set(TABLES),'only two music tables')
 old=bytearray(target)
 for p in patches:
  before,after=bytes.fromhex(p['old_hex']),bytes.fromhex(p['new_hex']);off=p['address']-0x80030000+2048
  need(len(before)==len(after)==SIZE and old[off:off+SIZE]==after,'table preimage/size')
  for start,size in struct.iter_unpack('<II',after):need(size>0 and start+size<=0xffffffff,'bounded positive tuples')
  old[off:off+SIZE]=before
 need(sha(old)==MEM8_SHA,'all other target bytes exactly MEM8')
 return True
