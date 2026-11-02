# SPDX-License-Identifier: MIT
"""Native-instruction synthetic ownership tests, not live gameplay evidence."""
import unittest
from native_mips import Machine, words
from test_map_postdecode_hook import HiLoMachine
import test_mapped_final_prompt_adapter as fixtures
from test_mapped_final_prompt_adapter import run, BASE, STATE, RETURN
import mapped_final_prompt_adapter as old
import prepared_confirmation as p
READY=STATE+0x200
WRAP=BASE+0x2000

@unittest.skipUnless(__import__('test_player_decision_boundary').BOOT.is_file(), 'private originals unavailable')
class PreparedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.AdapterTests.setUpClass()
        cls.boot,cls.mp=fixtures.AdapterTests.boot,fixtures.AdapterTests.mp
        cls.native=fixtures.AdapterTests.native
        blob,a=old.generate(BASE,STATE,ready_address=READY)
        wrap,cls.asm=p.generate(WRAP,STATE,a.labels,READY)
        cls.code=dict(cls.native);cls.code.update(words(blob,BASE));cls.code.update(words(wrap,WRAP))
    def machine(self,kind):
        m=fixtures.AdapterTests.machine(self,kind)
        m.__class__=HiLoMachine
        for i,b in enumerate(p.AFTER):m.put(p.PREPARATION+i,b,1)
        for site in p.SHOW_SITES:
            for i,b in enumerate(p.SHOW_AFTER):m.put(site+i,b,1)
        m.put(p.WINDOW_FLAGS,0x008B0004)
        m.put(READY,1)
        return m
    def helper(self,m,name):
        m.pc=self.asm.labels[name];m.next_pc=m.pc+4;m.r[29]=0x801FF000;m.r[31]=RETURN
        before=list(m.r)
        for _ in range(10000):
            if m.pc==RETURN:break
            if m.pc==p.DRAW_SYNC:
                self.assertEqual(m.r[4],0);m.r[2]=0;m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:self.fail('helper budget')
        self.assertEqual(m.r,before);self.assertFalse(m.load_hazards)
    def prepare(self,m,kind,held=0,mapped=0):
        m.put(old.IP,p.PLAYER_PUBLICATION_IP if kind==old.PLAYER else p.COUNTER_READY_IP)
        m.put(old.OPCODE,0x0e);m.put(0x800FDE7C,held);m.put(0x800FE030,mapped)
        self.helper(m,'observe')
    def sample(self,m,kind,held,value,native_value=None):
        native_value=value if native_value is None else native_value
        m.r=[0x12340000+i for i in range(32)];m.r[0]=0;m.r[29]=0x801FF000;m.r[31]=RETURN
        name='player' if kind==old.PLAYER else 'counter';reg=4 if kind==old.PLAYER else 3
        m.put(old.IP,0x8011731F if kind==old.PLAYER else 0x801174D5)
        m.put(old.OPCODE,0x2a if kind==old.PLAYER else 0x0e)
        m.put(0x800FDE7C,held);m.put(0x800FE030,value)
        m.r[reg]=value;m.r[2]=1;m.r[6]=1
        for off,r in [(24,31),(20,17),(16,16)]:m.put(m.r[29]+off,m.r[r])
        n=Machine(self.native,old.HOOKS[name][0],m.r);n.memory=dict(m.memory);n.r[reg]=native_value
        stop=0x800BF2BC if kind==old.COUNTER and native_value==0 else RETURN
        m.pc=self.asm.labels[name];m.next_pc=m.pc+4
        run(n,stop);run(m,stop);self.assertEqual(m.r,n.r)
        def clean(mem):return {a:v for a,v in mem.items() if not (STATE<=a<STATE+old.STATE_SIZE or 0x801FEF00<=a<0x801FF000)}
        self.assertEqual(clean(m.memory),clean(n.memory));self.assertFalse(m.load_hazards)
    def test_first_poll_square_after_preparation_no_neutral_poll(self):
        for kind in (old.PLAYER,old.COUNTER):
            for caller in ([0x801165B3,0x801171CD] if kind==old.PLAYER else [0x80116F71]):
                m=self.machine(kind);m.put(old.STACK+4,caller);self.prepare(m,kind)
                self.assertEqual(m.get(STATE+old.ARMED),1)
                m.put(old.IP,0x8011731A if kind==old.PLAYER else 0x801174D1);m.put(old.OPCODE,0xa)
                self.helper(m,'observe');self.sample(m,kind,0x80,0x80,0xa0)
                self.assertEqual(m.get(STATE+old.EVENT),kind)
    def test_fresh_circle_after_preparation_and_held_decisions_rejected(self):
        for kind in (old.PLAYER,old.COUNTER):
            m=self.machine(kind);self.prepare(m,kind);self.sample(m,kind,0x20,0x20)
            for key in (0x20,0x80):
                m=self.machine(kind);self.prepare(m,kind,key,key)
                self.sample(m,kind,key,key,key&~0x20)
                self.assertEqual(m.get(STATE+old.EVENT),0)
                self.sample(m,kind,0,0);self.sample(m,kind,0x80,0x80,0xa0)
                self.assertEqual(m.get(STATE+old.EVENT),kind)
    def test_choice_rows_not_broadened_and_return_to_start_can_arm(self):
        for choice in (1,2,3):
            m=self.machine(old.COUNTER);m.put(0x800FDE18,choice,1);self.prepare(m,old.COUNTER)
            self.sample(m,old.COUNTER,0x80,0x80);self.assertEqual(m.get(STATE+old.EVENT),0)
            self.sample(m,old.COUNTER,0x20,0x20)  # native settings remain operable
            m.put(0x800FDE18,0,1);self.prepare(m,old.COUNTER)
            self.sample(m,old.COUNTER,0x80,0x80,0xa0);self.assertEqual(m.get(STATE+old.EVENT),old.COUNTER)
    def test_escape_reset_changed_owner_and_unready_do_not_transfer(self):
        for kind in (old.PLAYER,old.COUNTER):
            for mutation in (lambda m:self.helper(m,'reset'),lambda m:m.put(old.STACK,0x80116004),lambda m:m.put(READY,0)):
                m=self.machine(kind);self.prepare(m,kind);mutation(m);self.sample(m,kind,0x80,0x80)
                self.assertEqual(m.get(STATE+old.EVENT),0)
            m=self.machine(kind);self.prepare(m,kind);m.put(old.IP,0x801173FB);m.put(old.OPCODE,0x21)
            self.helper(m,'observe');self.sample(m,kind,0x80,0x80);self.assertEqual(m.get(STATE+old.EVENT),0)
    def test_actual_music_handler_same_track_suppression_and_return_address(self):
        # Native selection executes; grid/pilot/current-track values are synthetic.
        # This does not execute SPU/CD services or establish gameplay timing.
        for same in (False, True):
            results=[]
            for moved in (False,True):
                m=self.machine(old.PLAYER)
                operand=0x80117313 if moved else 0x80117317
                m.put(operand,0x1b,1);m.put(operand+1,0xf9,1);m.put(old.IP,operand)
                m.put(0x800FE00C,16,2);m.put(0x800FE014,16,2)
                m.put(0x80101878,0,1);m.put(0x80101880,0,1)
                m.put(0x801598C8,0x801c0000);m.put(0x801c0000,1,1)
                m.put(0x800F76D6,0,1);m.put(0x80100E42,0,2);m.put(0x80100E62,1,2)
                m.put(0x800919E4,0x801b0000);m.put(0x801b0000,0x100);m.put(0x801b0004,0x200)
                m.put(0x801b0106,2,1);m.put(0x801b020a,3,1);m.put(0x800F7DBE,7,1)
                m.put(0x8007808C,1);m.put(0x800814FE,0xff07 if same else 0xff08,2)
                m.put(0x8007253C,0x801b1000);m.put(0x801b10d0,0x200)
                m.put(old.DEPTH,2);m.r[31]=RETURN;m.pc=0x800c1428;m.next_pc=m.pc+4
                run(m,RETURN)
                self.assertFalse(m.load_hazards)
                self.assertEqual(m.get(old.DEPTH),2 if same else 3)
                if same:self.assertEqual(m.get(old.IP),operand+2)
                else:
                    self.assertEqual(m.get(old.IP),0x801b12d0)
                    self.assertEqual(m.get(old.STACK+8),operand+2)
                results.append(m.get(0x800fd7fc))
            self.assertEqual(results, [0xffffffff,0xffffffff] if same else [7,7])

    def test_exact_host_reorder_and_early_show_only(self):
        patched=p.reordered_map(self.mp);off=p.PREPARATION-p.MAP_BASE
        expected=bytearray(self.mp);expected[off:off+7]=p.AFTER
        for site in p.SHOW_SITES:expected[site-p.MAP_BASE+2]=0
        self.assertEqual(patched,bytes(expected))
        with self.assertRaises(ValueError):p.reordered_map(patched)
    def test_visibility_after_formatter_once_and_cancelled_owner(self):
        for kind in (old.PLAYER,old.COUNTER):
            for held in (0,0x20,0x80):
                m=self.machine(kind);self.prepare(m,kind,held,held)
                self.assertEqual(m.get(p.WINDOW_FLAGS)&1,0)
                m.put(old.IP,0x8011731A if kind==old.PLAYER else 0x801174D1);m.put(old.OPCODE,0xa)
                self.helper(m,'observe');self.assertEqual(m.get(p.WINDOW_FLAGS),0x008B0005)
                self.assertEqual(m.get(STATE+p.PUBLISH_PENDING),0)
                m.put(p.WINDOW_FLAGS,0x008B0004)
                self.helper(m,'observe');self.assertEqual(m.get(p.WINDOW_FLAGS)&1,0)
            for mutation in (
                    lambda m:self.helper(m,'reset'),
                    lambda m:m.put(old.STACK+4,0x80110000),
                    lambda m:m.put(old.STACK,0x80110004),
                    lambda m:m.put(STATE+old.GEN,m.get(STATE+old.GEN)+1),
                    lambda m:m.put(READY,0)):
                m=self.machine(kind);self.prepare(m,kind);mutation(m)
                m.put(old.IP,0x8011731A if kind==old.PLAYER else 0x801174D1);m.put(old.OPCODE,0xa)
                self.helper(m,'observe');self.assertEqual(m.get(p.WINDOW_FLAGS)&1,0)
    def test_formatter_rebuild_is_scoped_preserves_selection_and_fences(self):
        for valid in (True,False):
            m=self.machine(old.PLAYER);self.prepare(m,old.PLAYER)
            m.put(old.IP,0x80117317 if valid else 0x801174b9)
            m.put(0x80116180,12,1);m.put(0x80100E34,0x800b1234)
            selection=bytes((i*7+3)&255 for i in range(100))
            for i,b in enumerate(selection):m.put(0x800FDE18+i,b,1)
            m.r=[0x11110000+i for i in range(32)];m.r[0]=0;m.r[29]=0x801ff000;m.r[31]=RETURN
            before=list(m.r);m.pc=self.asm.labels['formatter'];m.next_pc=m.pc+4;calls=[]
            for _ in range(10000):
                if m.pc==p.NATIVE_FORMATTER:break
                if m.pc==p.NATIVE_INITIALIZER:
                    calls.append('init');self.assertEqual(m.get(m.get(old.IP),2),0x0c00)
                    for i in range(100):m.put(0x800FDE18+i,i,1)
                    m.put(0x80116180,99,1);m.put(0x80100E34,0xbad)
                    m.r[2]=0x6002;m.pc=m.r[31];m.next_pc=m.pc+4
                elif m.pc==p.DRAW_SYNC:
                    calls.append('fence');self.assertEqual(m.r[4],0)
                    # Stress all caller-clobbered regs, including owner pointer.
                    ret=m.r[31]
                    for r in range(2,16):m.r[r]=0xdead0000+r
                    m.hi=123;m.lo=456;m.pc=ret;m.next_pc=m.pc+4
                else:m.step()
            else:self.fail('formatter budget')
            self.assertEqual(calls,['init','fence'] if valid else [])
            self.assertEqual(m.r,before);self.assertEqual(m.get(old.IP),0x80117317 if valid else 0x801174b9)
            self.assertEqual(bytes(m.get(0x800FDE18+i,1)for i in range(100)),selection)
            self.assertEqual(m.get(0x80116180,1),12);self.assertEqual(m.get(0x80100E34),0x800b1234)
            self.assertFalse(m.load_hazards)

    def test_original_visibility_handler_hides_before_music(self):
        for site in p.SHOW_SITES:
            m=self.machine(old.PLAYER);m.put(p.WINDOW_FLAGS,0x008B0005)
            # 0E dispatcher consumes major opcode; native0E01 sees 01 00 00.
            m.put(old.IP,site+1);m.pc=0x800BF0AC;m.next_pc=m.pc+4;m.r[31]=RETURN
            run(m,RETURN);self.assertEqual(m.get(p.WINDOW_FLAGS),0x008B0004)
            self.assertEqual(m.r[2],0x6003)

class PostdecodeTests(unittest.TestCase):
    def test_foreign_caller_tail_calls_without_postprocessing(self):
        blob,a=p.generate_postdecode(0x80209000,0x81230000,READY)
        r=[0x12340000+i for i in range(32)];r[0]=0;r[29]=0x801ff000;r[31]=RETURN
        m=HiLoMachine(words(blob,0x80209000),a.labels['entry'],r)
        run(m,0x81230000);self.assertEqual(m.r,r);self.assertFalse(m.load_hazards)
    def test_unique_exact_postdecode_edit_plan(self):
        import map_postdecode_hook as post
        original,a=post.generate(player_target=0x80204000)
        edits=p.postdecode_core_edits(original,post.BASE,0x80204000,0x802604d4,0x80260900)
        self.assertTrue(edits)
        for address,before,after in edits:
            self.assertEqual(__import__('struct').unpack_from('<I',original,address-post.BASE)[0],before)
            self.assertNotEqual(before,after)
        with self.assertRaises(ValueError):p.postdecode_core_edits(original+original,post.BASE,0x80204000,0x802604d4,0x80260900)
    def test_install_full_abi_and_fail_closed_preimage(self):
        for ready,bad in ((1,False),(0,False),(1,True)):
            blob,a=p.generate_postdecode(0x80209000,0x81230000,READY)
            r=[0x12340000+i for i in range(32)];r[0]=0;r[29]=0x801FF000;r[31]=p.DECODER_RETURN
            m=HiLoMachine(words(blob,0x80209000),a.labels['entry'],r);m.hi=123;m.lo=456
            for i,b in enumerate(p.BEFORE):m.put(p.PREPARATION+i,b,1)
            for site in p.SHOW_SITES:
                for i,b in enumerate(p.SHOW_BEFORE):m.put(site+i,b,1)
            if bad:m.put(p.PREPARATION+6,0,1)
            before=dict(m.memory);flush=0;calls=0
            for _ in range(2000):
                if m.pc==p.DECODER_RETURN:break
                if m.pc==0x81230000:
                    calls+=1;m.put(READY,ready);m.r[2]=0x80157440
                    m.pc=m.r[31];m.next_pc=m.pc+4
                elif m.pc==p.FLUSH:
                    flush+=1;self.assertEqual(m.get(READY),0);ret=m.r[31]
                    for i in range(1,32):
                        if i not in (29,31):m.r[i]=0xaabb0000+i
                    m.hi=789;m.lo=987;m.pc=ret;m.next_pc=ret+4
                else:m.step()
            else:self.fail('budget')
            expected=r[:];expected[2]=0x80157440
            self.assertEqual(m.r,expected);self.assertEqual((m.hi,m.lo),(123,456));self.assertFalse(m.load_hazards)
            success=bool(ready and not bad);self.assertEqual(calls,1);self.assertEqual(flush,int(success));self.assertEqual(m.get(READY),int(success))
            actual=bytes(m.get(p.PREPARATION+i,1) for i in range(7))
            self.assertEqual(actual,p.AFTER if success else bytes(before[p.PREPARATION+i] for i in range(7)))


@unittest.skipUnless(__import__('test_map_decode_cache').PACKED_FILE.is_file(), 'private MAP packed unavailable')
class IntegratedDecodeTests(unittest.TestCase):
    def test_real_decoder_crc_installer_chain(self):
        import test_map_postdecode_hook as fixtures_post
        import test_map_decode_cache as data
        import map_postdecode_hook as post
        import skip_component_layout as layout
        import f_style_integration as integration
        core,_,manifest=layout.generate()
        ext,info=integration.prepared_components(core,manifest)
        core=integration.replace_core_words(core,info['core_edits'])
        boot=data.BOOT.read_bytes();packed=data.PACKED_FILE.read_bytes()
        code=words(boot[2048:],0x80030000);code.update(words(core,layout.CODE));code.update(words(ext,info['base']))
        code[post.CALLSITE]=(3<<26)|((info['postdecode_entries']['entry']>>2)&0x3ffffff)
        regs=[0x12340000+i for i in range(32)];regs[0]=0;regs[29]=data.SP;regs[31]=data.STOP
        m=HiLoMachine(code,0x800BE828,regs);m.executed=data.Count();m.writes=data.Count()
        m.memory.update({layout.CODE+i:b for i,b in enumerate(core)})
        m.memory.update({info['base']+i:b for i,b in enumerate(ext)})
        for addr,value in ((0x80030A6C,post.DESTINATION),(0x80030A78,post.DESTINATION+post.DECODED_LENGTH),(0x80030A7C,0x5B30),(0x800785EC,0),(0x800FE2D0,0x20),(0x8010289C,2)):
            m.put(addr,value)
        state=layout.ADDR['postdecode']
        for off in range(0,post.STATE_BYTES,4):m.put(state+off,0)
        m.put(state+post.KEY,post.MAGIC)
        reads=decodes=flush=0
        for _ in range(20000000):
            if m.pc==data.STOP:break
            if m.pc==0x80032A18:
                reads+=1
                for i,b in enumerate(packed):m.put(post.SOURCE+i,b,1)
                m.r[2]=post.SOURCE;m.pc=m.r[31];m.next_pc=m.pc+4
            elif m.pc in (0xa0,p.FLUSH):
                if m.pc==p.FLUSH:
                    # Execute native thunk, then intercept only the BIOS vector.
                    m.step();continue
                flush+=1;self.assertEqual(m.get(state+post.READY),0)
                ret=m.r[31]
                for i in range(1,32):
                    if i not in (29,31):m.r[i]=0xaabb0000+i
                m.hi=0xdeadbeef;m.lo=0xcafebabe;m.pc=ret;m.next_pc=ret+4
            else:
                if m.pc==post.NATIVE:decodes+=1
                m.step()
        else:self.fail('native decoder budget')
        self.assertEqual((reads,decodes,flush),(1,1,2))
        self.assertEqual(m.get(state+post.READY),1)
        self.assertEqual(bytes(m.get(p.PREPARATION+i,1)for i in range(7)),p.AFTER)
        self.assertEqual(m.get(post.PATCH),(2<<26)|((info['adapter_entries']['player']>>2)&0x3ffffff))
        self.assertEqual(m.get(post.PATCH+4),0);self.assertFalse(m.load_hazards)
        expected=bytearray(p.reordered_map(data.DECODED_FILE.read_bytes()))
        off=post.PATCH-p.MAP_BASE
        __import__('struct').pack_into('<II',expected,off,m.get(post.PATCH),0)
        self.assertEqual(bytes(m.get(p.MAP_BASE+i,1)for i in range(len(expected))),bytes(expected))

if __name__=='__main__':unittest.main()
