import copy
import json
from pathlib import Path
import random
import struct
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from compact_controls import encode_profile,decode_profile,seal,HEADER as CONTROL_HEADER
from launch_recipes import encode_recipe,decode_recipe,validate_recipe,tape48_template,operation,identity,LaunchSession
from spectrum_keyboard import key_ids,read_port
from input_profiles import InputRouter

class ControlsLaunchTests(unittest.TestCase):
    def setUp(self):
        self.profile=json.loads((ROOT/'fixtures/controls/qaop.json').read_text())
        self.recipe={'version':1,'releaseSHA256':'a'*64,'romSHA256':'b'*64,'model':'48k','format':'sna','timeoutFrames':600,
            'operations':[operation('CONFIGURE',timeout=30),operation('MOUNT_MEDIA',timeout=30),
                          operation('RESTORE_SNAPSHOT',timeout=30),operation('RELEASE_GUEST',timeout=30),operation('FINISH')]}
    def session(self,r=None):
        r=r or self.recipe;router=InputRouter(decode_profile(encode_profile(self.profile)))
        session=LaunchSession(decode_recipe(encode_recipe(r)),router,[identity(r)],epoch=7)
        session.start(*identity(r));return session,router
    def ack(self,s,guest=None,ok=True):
        p=s.pending['command'];held=p['command'] in ('CONFIGURE','MOUNT_MEDIA','RESTORE_SNAPSHOT','HOLD_GUEST')
        return s.acknowledge(p['sequence'],ok,guest or ('HELD' if held else 'RUNNING'),p['epoch'])
    def test_profile_roundtrip_and_generic_exact_hash(self):
        for digest in (None,'0'*64,'c'*64):
            p=copy.deepcopy(self.profile);p['releaseSHA256']=digest;p['name']=p['id']
            decoded=decode_profile(encode_profile(p));self.assertEqual(decoded,p)
            r=InputRouter(decoded);r.take('GAME');r.update([]);r.update(['A']);self.assertEqual(r.matrix()[7],1)
    def test_compact_profile_retains_virtual_actions_and_scheduling(self):
        p=copy.deepcopy(self.profile);p['joystickMode']='kempston'
        p['actions'][0]['behavior']='toggle'
        p['actions'][1].update(behavior='pulse',frames=3)
        p['actions'][2].update(behavior='sequence',steps=[{'targets':{'keys':[0,36],'joystick':['FIRE']},'frames':2},{'targets':{'keys':[30],'joystick':[]},'frames':1}])
        decoded=decode_profile(encode_profile(p));a=InputRouter(p);b=InputRouter(decoded)
        for r in (a,b):
            r.take('LIVE_TRAY')
            for action in p['actions'][:3]:r.action('tray:'+action['id'],action['id'])
        for _ in range(8):
            self.assertEqual((a.matrix(),a.joystick()),(b.matrix(),b.joystick()))
            a.update([]);b.update([])
        a.take('LIBRARY');b.take('LIBRARY');self.assertEqual(b.matrix(),[0]*8)

    def test_maximum_profile(self):
        p=copy.deepcopy(self.profile);p['actions']=[];p['bindings']=[];p['layers']=8
        for i in range(32):
            p['actions'].append({'id':f'a{i}','name':'ç'*16,'behavior':'sequence','targets':{'keys':[0,36],'joystick':[]},'frames':120,
                'steps':[{'targets':{'keys':[j%40],'joystick':[]},'frames':37} for j in range(16)]})
            p['bindings'].append({'buttons':['A'],'layer':i%8,'action':f'a{i}'})
        # Unique chords within each layer.
        buttons=['A','B','X','Y']
        for i,b in enumerate(p['bindings']):b['buttons']=[buttons[i//8]]
        blob=encode_profile(p);self.assertLessEqual(len(blob),16384);self.assertEqual(encode_profile(decode_profile(blob)),blob)
    def test_crc_covers_identity_and_all_truncations(self):
        for blob,decoder in [(encode_profile(self.profile),decode_profile),(encode_recipe(self.recipe),decode_recipe)]:
            for length in range(len(blob)):
                with self.assertRaises(ValueError):decoder(blob[:length])
            for position in range(len(blob)):
                bad=bytearray(blob);bad[position]^=1
                with self.assertRaises(ValueError):decoder(bad)
            with self.assertRaises(ValueError):decoder(blob+b'\0')
    def test_forged_crc_semantic_bounds(self):
        profile=encode_profile(self.profile)
        for offset,value in [(48,2),(50,33),(56,9),(60,0xff),(64+4,9),(64+16,0xff)]:
            b=bytearray(profile);b[offset]=value
            with self.subTest(offset=offset),self.assertRaises(ValueError):decode_profile(seal(b))
        recipe=encode_recipe(self.recipe)
        for offset,value in [(80,9),(88,1),(96,255),(97,1),(104+5,1)]:
            b=bytearray(recipe);b[offset]=value
            with self.subTest(offset=offset),self.assertRaises(ValueError):decode_recipe(seal(b))
    def test_random_malformed_blobs_fail_closed(self):
        rng=random.Random(43)
        for decoder,blob in [(decode_profile,encode_profile(self.profile)),(decode_recipe,encode_recipe(self.recipe))]:
            for _ in range(200):
                b=bytearray(blob)
                for _ in range(3):b[rng.randrange(len(b))]=rng.randrange(256)
                try:decoder(seal(b))
                except ValueError:pass
                else:
                    encoder=encode_profile if decoder is decode_profile else encode_recipe
                    self.assertEqual(encoder(decoder(seal(b))),seal(b))
    def test_keyboard_rows_shifts_and_multiple_row_select(self):
        self.assertEqual(key_ids(['CAPS_SHIFT','SYMBOL_SHIFT','J','P','ENTER']),[0,36,33,25,30])
        for key in range(40):
            address=(0xff^(1<<(key//5)))<<8
            self.assertEqual(read_port([key],address),31^(1<<(key%5)))
        self.assertEqual(read_port([0,36],0x7efe),28)
        self.assertEqual(read_port([0,36],0xfffe),31)
        with self.assertRaises(ValueError):read_port([40],0)
    def test_snapshot_acknowledged_completion_and_neutral_input(self):
        s,r=self.session()
        while s.state=='RUNNING':
            s.tick()
            if s.pending:self.ack(s)
        self.assertEqual(s.state,'COMPLETE');self.assertEqual(r.owner,'GAME');self.assertEqual(r.matrix(),[0]*8)
        r.update(['A']);self.assertEqual(r.matrix(),[0]*8);r.update([]);r.update(['A']);self.assertEqual(r.matrix()[7],1)
    def test_qualification_and_prior_launch_ack(self):
        r=InputRouter(self.profile);s=LaunchSession(self.recipe,r,[],epoch=7)
        with self.assertRaises(ValueError):s.start(*identity(self.recipe))
        s,_=self.session();s.tick();sequence=s.pending['command']['sequence']
        self.assertFalse(s.acknowledge(sequence,True,'HELD',6));self.assertFalse(s.acknowledge(True,True,'HELD',7))
        self.assertEqual(s.index,0);self.ack(s);self.assertFalse(s.acknowledge(sequence,True,'HELD',7))
    def test_cancel_releases_keys_and_rejects_late_completion(self):
        recipe=copy.deepcopy(self.recipe);recipe['operations']=[operation('RELEASE_GUEST',timeout=30),operation('PRESS_KEYS',keys=[0,36]),operation('WAIT_FRAMES',20),operation('FINISH')]
        s,r=self.session(recipe);s.tick();old=s.pending['command'];self.ack(s);s.tick();self.assertNotEqual(r.matrix(),[0]*8)
        self.assertTrue(s.cancel());self.assertEqual(r.matrix(),[0]*8);self.assertEqual(s.state,'ABORTING')
        self.assertFalse(s.acknowledge(old['sequence'],True,'RUNNING',7));self.ack(s);self.assertEqual(s.state,'CANCELED');self.assertEqual(s.guest,'HELD')
    def test_failures_and_hold_timeout(self):
        s,r=self.session();s.tick();self.ack(s,ok=False);self.assertEqual(s.state,'ABORTING')
        for _ in range(120):s.tick()
        self.assertEqual((s.state,s.guest,s.error),('ERROR','UNKNOWN','HOLD_TIMEOUT'));self.assertEqual(r.matrix(),[0]*8)
        s,_=self.session();s.tick()
        for _ in range(30):s.tick()
        self.assertEqual(s.error,'COMMAND_TIMEOUT');self.ack(s);self.assertEqual(s.state,'ERROR')
    def test_tape_template_matrix_trace_and_fresh_conditions(self):
        recipe=tape48_template('a'*64,'b'*64);s,r=self.session(recipe);seen=[];previous=None
        for _ in range(200):
            keys=tuple(sorted(s.keys))
            if keys and keys!=previous:seen.append(keys)
            previous=keys
            s.tick({'BOOT_READY':True,'LOAD_COMPLETE':True},epoch=7)
            if s.pending:self.ack(s)
            if s.state=='COMPLETE':break
        self.assertEqual(s.state,'COMPLETE');self.assertEqual(seen,[(33,),(25,36),(25,36),(30,)])
        s,_=self.session(recipe)
        for _ in range(15):
            s.tick({'BOOT_READY':True},epoch=6)
            if s.pending:self.ack(s)
        self.assertIsNotNone(s.wait);self.assertEqual(s.index,3)
    def test_condition_timeout_and_unsafe_finish(self):
        for ops,error in [([operation('RELEASE_GUEST',timeout=10),operation('WAIT_CONDITION',0,timeout=3),operation('FINISH')],'CONDITION_TIMEOUT'),
                          ([operation('RELEASE_GUEST',timeout=10),operation('PRESS_KEYS',keys=[33]),operation('FINISH')],'UNSAFE_FINISH')]:
            recipe=copy.deepcopy(self.recipe);recipe['operations']=ops;s,r=self.session(recipe)
            for _ in range(10):
                s.tick()
                if s.pending and s.state=='RUNNING':self.ack(s)
                if s.state=='ABORTING':break
            self.assertEqual(s.error,error);self.assertEqual(r.matrix(),[0]*8);self.ack(s)
    def test_schema_rejects_arbitrary_operations_and_missing_terminal(self):
        for change in ('opcode','identity','bounds','keys','bad_key_type','terminal'):
            r=copy.deepcopy(self.recipe)
            if change=='opcode':r['operations'][0]['op']='POKE'
            if change=='identity':r['romSHA256']=None
            if change=='bounds':r['operations']*=20
            if change=='keys':r['operations'][0]['keys']=[0]
            if change=='bad_key_type':r['operations'][0]['keys']=[{}]
            if change=='terminal':r['operations'].pop()
            with self.subTest(change=change),self.assertRaises(ValueError):validate_recipe(r)

if __name__=='__main__':unittest.main()
