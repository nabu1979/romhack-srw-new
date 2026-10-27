# SPDX-License-Identifier: MIT
"""Source-only deterministic linker checks; no private assets or game execution."""
import hashlib,unittest
import skip_component_layout as layout
import map_task_driver as task

class ComponentLayoutTests(unittest.TestCase):
    def test_deterministic_capacity_spans_and_unfinished_status(self):
        code,script,m=layout.generate();self.assertEqual((code,script,m),layout.generate())
        self.assertEqual(len(code),65536);self.assertFalse(m['installable'])
        self.assertEqual(m['status'],'UNFINISHED_NOT_INSTALLABLE');self.assertTrue(m['unlinked'])
        layout.validate_spans(m['spans'])
        self.assertEqual(m['ready_address'],0x80211a04)
        self.assertEqual(m['texture_rect'],[322,8,60,240])
        self.assertLess(m['code_used_through'],layout.CODE_END)
        for component in m['components'].values():
            lo=component['base'];hi=lo+component['bytes']
            self.assertEqual(hashlib.sha256(code[lo-layout.CODE:hi-layout.CODE]).hexdigest(),component['sha256'])
            self.assertTrue(all(lo<=p<=hi and p%4==0 for p in component['labels'].values()))
        self.assertEqual(m['components']['old_anchored_core']['base'],0x80200000)
        self.assertEqual(len(m['components']),25)
        self.assertTrue(m['two_pass_forward_links_resolved'])
        for name in ('presentation_master','presentation_controller','display_gate','event_sequence','presentation_transaction','normal_guard'):
            self.assertIn(name,m['components'])
        self.assertNotIn('resource_guard',m['components'])
        self.assertEqual(m['script_sha256'],hashlib.sha256(script).hexdigest())
    def test_all_real_callback_instructions_and_forward_resolution(self):
        import struct
        code,_,m=layout.generate()
        def body(name):
            c=m['components'][name];off=c['base']-layout.CODE
            return set(struct.unpack('<'+'I'*(c['bytes']//4),code[off:off+c['bytes']]))
        for name,target in m['real_callback_entries'].items():
            postcallers={'voltes.crc':'voltes_scene2_cut','assetcache.preflight':'asset_decode_cache','assetcache.crc':'asset_decode_cache','assetcache.reset':'postcommit_dispatch',
                         'postcommit.normal_admit':'postcommit_resources',
                         'postcommit.capture':'postcommit_ownership','postcommit.check':'postcommit_ownership',
                         'postcommit.owned_capture':'postcommit_token','postcommit.owned_check':'postcommit_token',
                         'postcommit.observe':'postcommit_dispatch','postcommit.mint':'display_gate','postcommit.reset':'display_gate'}
            caller=(postcallers[name]if name in postcallers else 'presentation_master'if name.startswith('master.')else
                    'presentation_controller'if name.startswith('controller.')else
                    'event_sequence'if name.startswith('sequence.')else
                    'frame_service'if name.startswith('frame.')else'display_gate')
            self.assertIn(0x0c000000|((target>>2)&0x03ffffff),body(caller),name)
        self.assertNotIn(0x0c000000|(((layout.CODE_END-4)>>2)&0x03ffffff),body('event_sequence'))
        self.assertEqual(m['addresses']['actors'],0x80212400)
        for name,size in [('master',64),('seal',32),('sequence',160),('transaction',64),('actors',712)]:
            row=next(s for s in m['spans']if s['name']=='state:'+name)
            self.assertEqual(row['end']-row['start'],size)
    def test_overlap_validator_rejects(self):
        with self.assertRaises(ValueError):layout.validate_spans([
            {'name':'a','start':0x80210000,'end':0x80210100},
            {'name':'b','start':0x80210080,'end':0x80210200}])
    def test_default_task_output_unchanged(self):
        b,a,s,sa,c=task.generate()
        self.assertEqual(hashlib.sha256(b).hexdigest(),'4b66abbe7157b6e62cebb1c28319ac1e6dc6068f4a742a88933072832881cb2b')
    def test_task_compact_layout_and_actual_code_collision(self):
        args=dict(base=0x80208000,state=0x80211900,scripts=0x80212200,scripts_end=0x80213000,
                  lease_state=0x80211400,pool=0x80223000)
        b,*_=task.generate(**args);self.assertLess(args['base']+len(b),0x80210000)
        with self.assertRaises(ValueError):task.generate(**{**args,'lease_state':0x80208040})

if __name__=='__main__':unittest.main()
