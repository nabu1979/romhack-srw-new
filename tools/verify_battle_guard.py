"""Original main MIPS-I VM branch/return instructions in a bounded synthetic model.
Not gameplay. Uses the bounded native_mips model; no ROM modifications. Inputs are hash-guarded.
"""
from pathlib import Path
import argparse, json, hashlib
from native_mips import Machine, words
if not __debug__:
 raise RuntimeError('verification assertions must not be disabled with Python -O')
BASE=0x80030000
DISPATCH=0x800b6e98

def create(b,mb,op,ip,condition=0xa5a5a5a1):
 r=[0x12340000+i for i in range(32)];r[0]=0;r[29]=0x801ff000;r[31]=0x80fffff0
 m=Machine(words(b,BASE),DISPATCH,r)
 m.memory.update({BASE+i:x for i,x in enumerate(b)})
 m.memory.update({0x80116370+i:x for i,x in enumerate(mb)})
 for a,v in [(0x800fdc4c,op),(0x800fdc48,ip),(0x800fdcf4,3),(0x800fdcfc,0),(0x8010174c,condition)]:m.put(a,v)
 for i in range(4):m.put(0x800fdca8+i*4,0x80116500+4*i)
 m.put(0x800fdca8+8,0x80116f99)
 for i in range(256):m.put(0x800fed60+i,(i*19+7)&255,1)
 m.put(0x800fed60,m.get(0x800fed60,1)&~0x40,1);m.put(0x800fed61,m.get(0x800fed61,1)&~2,1)
 return m

def run_to(m,op,ip):
 for _ in range(1000):
  m.step()
  if m.pc==DISPATCH and m.get(0x800fdc4c)==op and m.get(0x800fdc48)==ip:return
 raise AssertionError('did not reach expected VM boundary')

def run(boot_bytes, map_bytes):
 if hashlib.sha256(boot_bytes).hexdigest() != '72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50':
  raise ValueError('unrecognized main BOOT hash')
 if hashlib.sha256(map_bytes).hexdigest() != '32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab':
  raise ValueError('unrecognized main decoded MAP hash')
 b=boot_bytes[0x800:]
 def case(op,ip,condition=0xa5a5a5a1):return create(b,map_bytes,op,ip,condition)
 results=[]
 # First ordinary CALL07 3F: current stackdepth3 becomes4, return80116F99.
 m=case(7,0x80116f98);run_to(m,0x7f,0x8007402c)
 assert m.get(0x800fdcf4)==4 and m.get(0x800fdca8+12)==0x80116f99
 assert not m.load_hazards
 results.append({'case':'original07_3F_dispatch','instructions':len(m.executed),'depth_before':3,'depth_after':4,'callee_opcode':hex(m.get(0x800fdc4c)),'callee_operand_ip':hex(m.get(0x800fdc48)),'saved_return':hex(m.get(0x800fdca8+12)),'load_hazards':m.load_hazards})
 # Ordinary falseflag14 path advances to flag1 test without stack changes.
 m=case(0x92,0x80074040);run_to(m,0x8b,0x80074043)
 assert m.get(0x800fdcf4)==3 and m.get(0x8010174c)==0xa5a5a5a1
 assert not m.load_hazards
 results.append({'case':'original92_falseflag14','instructions':len(m.executed),'next_opcode':hex(m.get(0x800fdc4c)),'next_operand_ip':hex(m.get(0x800fdc48)),'depth':m.get(0x800fdcf4),'condition':hex(m.get(0x8010174c))})
 # Exact proposed debugger intervention: clear conditionbit once; storageflags unchanged.
 m=case(0x92,0x80074040);flags=bytes(m.get(0x800fed60+i,1) for i in range(256));stack=bytes(m.get(0x800fdca8+i,1) for i in range(16))
 m.put(0x8010174c,m.get(0x8010174c)&~1)
 run_to(m,0x20,0x80116f9a)
 assert m.get(0x800fdcf4)==2 and m.get(0x8010174c)==0xa5a5a5a0
 assert flags==bytes(m.get(0x800fed60+i,1) for i in range(256))
 assert stack==bytes(m.get(0x800fdca8+i,1) for i in range(16))
 assert 0x800b72cc in m.executed
 allowed={0x800fdc48,0x800fdc4c,0x800fdcfc,0x800fdcf4}
 assert all(a in allowed and n==4 for a,n,v in m.writes),m.writes
 assert not m.load_hazards
 results.append({'case':'one_shot_local_condition_override','instructions':len(m.executed),'next_opcode':hex(m.get(0x800fdc4c)),'next_operand_ip':hex(m.get(0x800fdc48)),'depth_before':3,'depth_after':2,'condition':hex(m.get(0x8010174c)),'event_flags_unchanged':True,'return_stack_bytes_unchanged':True,'native_store_addresses':sorted(set(hex(a) for a,n,v in m.writes)),'original_08_executed':True,'load_hazards':m.load_hazards})
 # The other observed3F call returns to its own caller, not hardcoded firstcaller.
 m=case(0x92,0x80074040,0xa5a5a5a0);m.put(0x800fdca8+8,0x80117340)
 run_to(m,0x0f,0x80117341)
 assert m.get(0x800fdcf4)==2 and not m.load_hazards
 results.append({'case':'second_observed_3F_caller_return','instructions':len(m.executed),'next_opcode':hex(m.get(0x800fdc4c)),'next_operand_ip':hex(m.get(0x800fdc48)),'depth_before':3,'depth_after':2,'saved_return':hex(m.get(0x800fdca8+8)),'load_hazards':m.load_hazards})
 return {'kind':'original-native VM instruction synthetic verification, NOT gameplay','model':'tools/native_mips.py','model_sha256':hashlib.sha256(Path(__file__).with_name('native_mips.py').read_bytes()).hexdigest(),'main_boot_sha256':hashlib.sha256(boot_bytes).hexdigest(),'main_map_sha256':hashlib.sha256(map_bytes).hexdigest(),'limitations':'No GPU/SPU/CD/timing/interrupts/RNG/outcomes modelled; arbitrary synthetic valid VM stack/state. Only executed supported opcodes; fail on missing memory/opcode or1000-instruction budget. Prelude, flagtest, animation, commit, rewards NOT executed here.','results':results}
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('boot',type=Path)
 parser.add_argument('decoded_map',type=Path)
 args=parser.parse_args()
 print(json.dumps(run(args.boot.read_bytes(),args.decoded_map.read_bytes()),indent=2))
