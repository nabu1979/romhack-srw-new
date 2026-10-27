# SPDX-License-Identifier: MIT
"""NEW synchronous music partial-read contract, not a resident hook.

SRW3 selected music raw cache uses aligned offsets; NEW's native32C08 contract
instead preserves sector prefix/suffix and returns dst+(offset&2047). Unknown
requests retain original behavior. This normalizer neither performs I/O nor
changes original SEQ/VAB/SPU lifetime. Keyed raw bytes can outlive MAP/VM root.
"""
from dataclasses import dataclass
SECTOR=2048
ISSUERS={0x8003420C:0x0C,0x80034248:0x0D}
MAX_SPAN=0x50000
@dataclass(frozen=True)
class Request:
 file:int; offset:int; logical:int; destination:int; raw_offset:int; span:int; result:int; key:tuple

def normalize(issuer,file,destination,offset,length,*,file_size,media_epoch,revision,tuples):
 """tuples is build-authenticated exact (file,offset,length) SEQ/VAB catalog.
 revision identifies authenticated current file/table layout (including BGM edits).
 Neither scene nor VM generation participates in immutable raw identity.
 """
 values=(issuer,file,destination,offset,length,file_size,media_epoch,revision)
 if any(type(v)is not int or not 0<=v<=0xffffffff for v in values):return None
 if ISSUERS.get(issuer)!=file or (file,offset,length) not in tuples:return None
 if length==0 or file_size==0 or media_epoch==0xffffffff or revision==0:return None
 if offset>=file_size or length>file_size-offset:return None
 prefix=offset&(SECTOR-1);raw_offset=offset-prefix
 span=(prefix+length+SECTOR-1)&-SECTOR
 if span<=0 or span>MAX_SPAN:return None
 if raw_offset+span>((file_size+SECTOR-1)&-SECTOR):return None
 # Caller remains the original low-RAM owner. No SDK pointer redirection.
 if destination&3 or not 0x80000000<=destination<0x80200000:return None
 if span>0x80200000-destination:return None
 return Request(file,offset,length,destination,raw_offset,span,destination+prefix,
                (0x4D550000|file,offset,length,media_epoch,revision))
