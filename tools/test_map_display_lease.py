# SPDX-License-Identifier: MIT
import struct,unittest
from native_mips import Machine,words
from map_display_lease import generate,FIELDS,STATE_BYTES,POOL_BYTES
from test_map_display_components import BOOT,load_code
STOP=0x81234560;OLDPOOL=0x80180000;PALETTE=0x801F0000;TOKEN=0x19791234
class LeaseTests(unittest.TestCase):
    def fixture(self):
        blob,a,c=generate();m=Machine(words(blob,c['base']),c['base'],[0]*32)
        m.memory.update({c['base']+i:v for i,v in enumerate(blob)})
        for i in range(STATE_BYTES):m.put(c['state']+i,0,1)
        for i in range(POOL_BYTES):m.put(c['pool']+i,0,1);m.put(OLDPOOL+i,(i*17+3)&255,1)
        for i in range(512):m.put(PALETTE+i,(i+7)&255,1);m.put(c['palette0']+i,(i+1)&255,1)
        for addr,n,_ in FIELDS:
            for i in range(n):m.put(addr+i,(addr+i*3)&255,1)
        for addr,v in ((0x80116328,OLDPOOL),(0x80100E38,PALETTE),(0x80116178,PALETTE),(0x800851AC,11),(0x80079BC4,(8<<16)|322),(0x80079BC8,(240<<16)|60)):
            m.put(addr,v)
        return m,a,c
    def call(self,m,a,name,*args):
        m.pc=a.labels[name];m.next_pc=m.pc+4;m.r[31]=STOP
        for i,value in enumerate(args):m.r[4+i]=value
        m.writes=[]
        for _ in range(100000):
            if m.pc==STOP:return m.r[2]
            m.step()
        raise AssertionError('budget')
    def test_setup_restore_exact_fields_palette_oldpool_untouched(self):
        m,a,c=self.fixture();before={addr:bytes(m.get(addr+i,1)for i in range(n))for addr,n,_ in FIELDS}
        pal=bytes(m.get(PALETTE+i,1)for i in range(512));old=bytes(m.get(OLDPOOL+i,1)for i in range(POOL_BYTES))
        self.assertEqual(self.call(m,a,'setup',TOKEN,OLDPOOL,PALETTE,11),1)
        self.assertEqual(m.get(0x80116328),c['pool']);self.assertEqual(m.get(c['state']),1)
        self.assertEqual(bytes(m.get(PALETTE+i,1)for i in range(512)),bytes((i+1)&255 for i in range(512)))
        for addr,n,v in m.writes:self.assertFalse(OLDPOOL<=addr<OLDPOOL+POOL_BYTES)
        for addr,size,_ in FIELDS[:8]:
            if addr!=0x80116328:
                for i in range(size):m.put(addr+i,0,1)
        self.assertEqual(self.call(m,a,'restore_palette_only',TOKEN),1)
        self.assertEqual(self.call(m,a,'restore',TOKEN),1)
        for addr,value in before.items():self.assertEqual(bytes(m.get(addr+i,1)for i in range(len(value))),value,hex(addr))
        self.assertEqual(bytes(m.get(PALETTE+i,1)for i in range(512)),pal)
        self.assertEqual(bytes(m.get(OLDPOOL+i,1)for i in range(POOL_BYTES)),old)
        self.assertEqual(m.get(c['state']),0);self.assertEqual(m.get(c['state']+4),0);self.assertFalse(m.load_hazards)
    def test_setup_rejects_before_any_write(self):
        for change in ('busy','token0','wrongpool','badrect','type1','pooldirty','badpalette','alias'):
            m,a,c=self.fixture();args=[TOKEN,OLDPOOL,PALETTE,11]
            if change=='busy':m.put(c['state'],1)
            elif change=='token0':args[0]=0
            elif change=='wrongpool':args[1]+=256
            elif change=='badrect':m.put(0x80079BC4,0)
            elif change=='type1':m.put(0x800851AC,75);args[3]=75
            elif change=='pooldirty':m.put(c['pool']+0xf0,1)
            elif change=='badpalette':m.put(0x80116178,PALETTE+4)
            elif change=='alias':args[2]=OLDPOOL;m.put(0x80100E38,OLDPOOL);m.put(0x80116178,OLDPOOL)
            self.assertEqual(self.call(m,a,'setup',*args),0,change);self.assertEqual(m.writes,[],change)
    def test_restore_wrong_owner_busy_or_changed_binding_no_write(self):
        for change in ('token','poolbusy','poolptr','binding','mapping','rect'):
            m,a,c=self.fixture();self.assertEqual(self.call(m,a,'setup',TOKEN,OLDPOOL,PALETTE,11),1)
            self.assertEqual(self.call(m,a,'restore_palette_only',TOKEN),1)
            token=TOKEN
            if change=='token':token+=1
            elif change=='poolbusy':m.put(c['pool']+4,1)
            elif change=='poolptr':m.put(0x80116328,OLDPOOL)
            elif change=='binding':m.put(0x800843D8,c['tiles']+4)
            elif change=='mapping':m.put(0x80080DB0,1,1)
            elif change=='rect':m.put(0x80079BC4,0)
            self.assertEqual(self.call(m,a,'restore',token),0,change);self.assertEqual(m.writes,[],change)
    def test_palette_return_keeps_pool_and_bindings_until_explicit_final_restore(self):
        m,a,c=self.fixture();original=bytes(m.get(PALETTE+i,1)for i in range(512))
        self.assertEqual(self.call(m,a,'setup',TOKEN,OLDPOOL,PALETTE,11),1)
        self.assertEqual(self.call(m,a,'restore',TOKEN),0);self.assertEqual(m.writes,[])
        bindings={addr:bytes(m.get(addr+i,1)for i in range(n))for addr,n,_ in FIELDS}
        self.assertEqual(self.call(m,a,'restore_palette_only',TOKEN+1),0);self.assertEqual(m.writes,[])
        self.assertEqual(self.call(m,a,'restore_palette_only',TOKEN),1)
        self.assertEqual(bytes(m.get(PALETTE+i,1)for i in range(512)),original)
        self.assertEqual(m.get(c['state']),1);self.assertEqual(m.get(c['state']+20),1)
        self.assertEqual(m.get(0x80116328),c['pool'])
        for addr,n,_ in FIELDS:self.assertEqual(bytes(m.get(addr+i,1)for i in range(n)),bindings[addr])
        self.assertTrue(all(PALETTE<=addr<addr+n<=PALETTE+512 or addr==c['state']+20 for addr,n,v in m.writes))
        # Native callbacks/upload/GPU fence remain a mandatory caller step;
        # this CPU-only test cannot assert that they occurred.
        self.assertEqual(self.call(m,a,'restore',TOKEN),1)
        self.assertEqual(m.get(0x80116328),OLDPOOL);self.assertEqual(m.get(c['state']+20),0)
    def test_original_root_derived_fourbyte_aligned_pool_is_not_rejected(self):
        m,a,c=self.fixture();old=0x80061504+0x8000
        for i in range(POOL_BYTES):m.put(old+i,(i*13+5)&255,1)
        m.put(0x80116328,old)
        before=bytes(m.get(old+i,1)for i in range(POOL_BYTES))
        self.assertEqual(self.call(m,a,'setup',TOKEN,old,PALETTE,11),1)
        self.assertEqual(self.call(m,a,'restore_palette_only',TOKEN),1)
        self.assertEqual(self.call(m,a,'restore',TOKEN),1)
        self.assertEqual(m.get(0x80116328),old)
        self.assertEqual(bytes(m.get(old+i,1)for i in range(POOL_BYTES)),before)
    def test_active_validation_is_readonly_and_allows_owned_live_task(self):
        m,a,c=self.fixture();self.assertEqual(self.call(m,a,'setup',TOKEN,OLDPOOL,PALETTE,11),1)
        m.put(c['pool']+32*256+0xf0,0x80212200)
        self.assertEqual(self.call(m,a,'validate_active',TOKEN),1);self.assertEqual(m.writes,[])
        self.assertEqual(self.call(m,a,'validate_active',TOKEN+1),0);self.assertEqual(m.writes,[])
        m.put(0x800843D8,c['tiles']+4)
        self.assertEqual(self.call(m,a,'validate_active',TOKEN),0);self.assertEqual(m.writes,[])
    def test_layout_overlap_bounds(self):
        for kw in ({'pool':0x80584000},{'frames':0x80599000},{'base':0x80100000},{'palette7':0x80800000},{'pool':0x80585004}):
            with self.assertRaises(ValueError):generate(**kw)

@unittest.skipUnless(BOOT.is_file(),'private original unavailable')
class NativeRectTests(unittest.TestCase):
    def test_palette_pointer_bound_to_original_lui_lw_and_bank32(self):
        # Recover the effective address from pinned original instructions,
        # not a fixture that merely agrees with this emitter's constants.
        code=load_code()
        addresses=[]
        for pc in (0x800EAB30,0x8014CDAC):
            lui,lw=code[pc],code[pc+4]
            self.assertEqual(lui>>26,15)
            self.assertEqual(lw>>26,35)
            register=(lui>>16)&31
            self.assertEqual(register,5)
            self.assertEqual((lw>>21)&31,register)
            self.assertEqual((lw>>16)&31,register)
            displacement=lw&65535
            if displacement&32768:displacement-=65536
            addresses.append((((lui&65535)<<16)+displacement)&0xffffffff)
        self.assertEqual(addresses,[0x80100E38,0x80100E38])
        self.assertIn((addresses[0],4,'palette base pointer'),FIELDS)
        self.assertNotIn(0x800F0E38,[address for address,_,_ in FIELDS])
        self.assertEqual(code[0x8014CDB4],(3<<26)|((0x800DC8E4>>2)&0x3ffffff))
        self.assertEqual(code[0x8014CDB8],(13<<26)|(4<<16)|32) # bank32 in JAL delay
        # Wrong old address is executable original code, not a data pointer.
        self.assertEqual(code[0x800F0E38]&63,3) # SRA

    def test_original_type0_rect_stops_before_gpu(self):
        for flags in (1,11,31,33,63):
            r=[0]*32;r[4]=0;r[5]=0;r[6]=0;r[29]=0x80570000;r[31]=STOP
            m=Machine(load_code(),0x80037B70,r);m.put(0x800851AC,flags);m.put(0x800851B0,0x80590000)
            for _ in range(200):
                if m.pc==0x80052150:break
                m.step()
            else:raise AssertionError('native rect budget')
            expected=(((flags>>1)&15)*64+2,((flags>>5)&1)*256+8,60,240)
            self.assertEqual(tuple(m.get(0x80079BC4+2*i,2)for i in range(4)),expected)
            self.assertEqual(m.r[4],0x80079BC4);self.assertEqual(m.r[5],0x80590000);self.assertFalse(m.load_hazards)
    def test_original_mapping0_clut_and_texturepage(self):
        code=load_code();slot=0x80571000;stack=0x80572000
        r=[0]*32;r[4]=slot;r[5]=0;r[29]=stack;r[31]=STOP
        m=Machine(code,0x80037E3C,r)
        m.put(slot,0);m.put(slot+6,65,2);m.put(0x800851AC,11);m.put(0x800612A0,0)
        for i in range(3):m.put(0x80080DB0+i,0,1)
        for _ in range(200):
            if m.pc==STOP:break
            m.step()
        else:raise AssertionError('mapping budget')
        word=m.get(slot);self.assertEqual(word,5<<20);self.assertEqual(m.get(slot+6,2),65)
        for pc,args,expected in ((0x800512A8,(word&255,((word&0x1fff)>>8)|0x1e0),0x7800),
                                  (0x800511E0,((word>>16)&3,(word>>18)&3,(word>>14)&0x3c0,(word>>16)&0x100),5)):
            m.pc=pc;m.next_pc=pc+4;m.r[31]=STOP
            for i,value in enumerate(args):m.r[4+i]=value
            for _ in range(100):
                if m.pc==STOP:break
                m.step()
            else:raise AssertionError('GPU packet encoding budget')
            self.assertEqual(m.r[2],expected)
        self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
