"""Private read-only captured-state comparison. No emulation or game mutation."""
from pathlib import Path
import hashlib,json,struct
R=Path(__file__).resolve().parents[3]
P=R/'private/user_states/v005-lethal-20261027T0332'
states=[]
for i in (1,2):
 r=(P/f'state{i}.ram').read_bytes();d=(P/f'state{i}.decoded').read_bytes();j=json.loads((P/f'state{i}_identity.json').read_text())
 def word(a):return struct.unpack_from('<I',r,a&0x7fffff)[0]
 assert d[39:46]==b'\x03\x00\x00\x00CPU'
 cpu={k:f'{struct.unpack_from("<I",d,o)[0]:08X}' for k,o in [('sp',178),('ra',186),('hi',190),('lo',194),('pc',198),('npc',202)]}
 j['cpu']=cpu;j['cpu_source']={'urls':['https://github.com/stenzek/duckstation/blob/master/src/core/cpu_core.cpp','https://github.com/stenzek/duckstation/blob/master/src/core/cpu_types.h'],'layout':'v82 payload46; four tick u32 fields16B; registers34 words at62; pc198,npc202','checked_by_parent_against_official_source':True}
 j['snapshot']['palette_first2048_sha256']=hashlib.sha256(r[0x65504:0x65d04]).hexdigest()
 j['snapshot']['call_stack_words']={f'{a:08X}':f'{word(a):08X}' for a in range(int(cpu['sp'],16),0x80200000,4)}
 (P/f'state{i}_identity.json').write_text(json.dumps(j,indent=2)+'\n');states.append(j)
old=(P.parent/'v004-20261027T0149/state2.decoded').read_bytes()
assert struct.unpack_from('<I',old,198)[0]==0x8004aa08
report={'status':'READ_ONLY v005 lethal dark-phase state capture, no production edits or emulation',
 'states':[{k:s[k] for k in ('state_sha256','ram_sha256','resident_core_sha256','cpu')} for s in states],
 'facts':[
 'Both full65536B cores match delivered v005 SHA74c41aeec0843ff1724c010cd865b6fa910d0f9d599890538320a42a72dc7e92.',
 'state2 frame33E9; controllerCONSUMED6 RESULT0 frame33E7; transactionDONE10 frame33E6; GPU RESTORED4; lease inactive and owned task inactive.',
 'state2 VM IP80117C8C opcode2B depth2 returnstack80116E3A,801177A7. Native postcommit child80117C66 is active after original3D00 at1779C.',
 'state2 CPU PC BFC02BAC RA800E9328 SP801FFF40; RAMstack801FFF58=80037DF8,801FFF70=8014CD30. Consistent with native2B00 ->80037D64 ->800E92E0 ->memset. Actual BIOS body not restored/decoded.',
 'state2 promptrecord0head008B0004 bit0 off; state1 head008B0005 bit0 on. Callback5 remains800DAB20. RAM visibility-off does not imply previously submitted pixels gone.',
 'palettebase80100E38 points80065504 in both; banks0/1 point801B2800 in both; full first2048B palette RAM identical, first512B also equal saved lease copy.',
 'texture0 imagepointer800851B0 is801B3000 before,0 in state2; it is not palette pointer.',
 'CC4DF70191 before,4FF70191 state2; callback15=80033144 before and0 state2.'
 ],
 'source_path':[
 {'script':'8011779C 3D00 ->1779E/177A1 flag branch ->177A4 shortcall80117C66 ->177A7 original record0hide'},
 {'script':'80117C82 0E0000;80117C85 2DFF00;80117C88 13000C;80117C8B 2B00;80117C8D 2B0700;80117C90 200481;80117C93 return'},
 {'native':'2B00 handler8014CCD8 resets arena/pool,8014CD28 calls80037D64,8014CD94/DA4 initializes texture owners,8014CDB4 registerspalette32. Snapshot currently in pool initialization before lattercalls.'}],
 'interpretation':'Dark capture is after skip display/restore handoff, inside original postcommit reinitialization, not pending custom GPU acquire/restore. Exact visual darkness producer, framebuffer/OT lifetime and fade versus absent geometry require separate GPU/source correlation.',
 'limits':['User labels1 beforeSquare and2 dark; state1 VM is finalprompt setup child8007423C, not exact input opcode.', 'No live GPU execution, no renderedpixel equivalence, no cause asserted solely from pointerzero.', 'No hold/fade deletion, no originalcommit bypass, no asset/task imports.']}
(P/'CAPTURE_COMPARISON.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
