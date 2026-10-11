import copy
import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from input_profiles import InputRouter,validate_profile,duplicate_profile,resolve_profile

class InputTests(unittest.TestCase):
    def setUp(self):
        self.p=json.loads((ROOT/'fixtures/controls/qaop.json').read_text())
        self.r=InputRouter(self.p);self.r.take('GAME');self.r.update([])
    def test_matrix_and_overlap(self):
        self.r.update(['A']);self.assertEqual(self.r.matrix()[7],1)
        self.r.action('tray:fire','fire');self.r.update([]);self.assertEqual(self.r.matrix()[7],1)
        self.r.action('tray:fire','fire',False);self.assertEqual(self.r.matrix(),[0]*8)
    def test_neutral_owner_and_layer(self):
        self.r.update(['A']);self.r.take('LIVE_TRAY');self.assertEqual(self.r.matrix(),[0]*8)
        self.r.close_tray();self.r.update(['A']);self.assertEqual(self.r.matrix(),[0]*8)
        self.r.update([]);self.r.update(['A']);self.assertEqual(self.r.matrix()[7],1)
        self.r.set_layer(0);self.assertEqual(self.r.matrix(),[0]*8)
    def test_escape_from_held_input(self):
        self.r.update(['A'])
        for i in range(17):self.assertIsNone(self.r.update(['A','START','SELECT']))
        self.assertEqual(self.r.update(['A','START','SELECT']),'escape')
        self.assertEqual(self.r.owner,'LIVE_TRAY');self.assertEqual(self.r.matrix(),[0]*8)
    def test_delayed_single_press(self):
        self.p['bindings'].append({'buttons':['START'],'layer':0,'action':'fire'})
        r=InputRouter(self.p);r.take('GAME');r.update([]);r.update(['START']);self.assertEqual(r.matrix()[7],0)
        r.update([]);self.assertEqual(r.matrix()[7],1);r.update([]);self.assertEqual(r.matrix()[7],0)
    def test_pulse_toggle_sequence(self):
        p=copy.deepcopy(self.p)
        p['actions'][4].update(behavior='pulse',frames=2)
        r=InputRouter(p);r.take('LIVE_TRAY');r.action('tray','fire');r.update([])
        self.assertEqual(r.matrix()[7],1);r.update([]);self.assertEqual(r.matrix()[7],0)
        p['actions'][4]['behavior']='toggle';r.replace_profile(p);r.action('tray','fire');r.action('physical','fire')
        r.action('tray','fire');self.assertEqual(r.matrix()[7],1);r.take('LIBRARY');self.assertEqual(r.matrix(),[0]*8)
        p['actions'][4].update(behavior='sequence',steps=[{'targets':{'keys':[0],'joystick':[]},'frames':1},{'targets':{'keys':[36],'joystick':[]},'frames':2}])
        r.replace_profile(p);r.take('LIVE_TRAY');r.action('tray','fire');self.assertEqual(r.matrix()[0],1)
        r.update([]);self.assertEqual(r.matrix()[7],2);r.update([]);r.update([]);self.assertEqual(r.matrix(),[0]*8)
    def test_resolution_copy_and_rejection(self):
        dup=duplicate_profile(self.p,'custom','My controls');dup['actions'][0]['targets']['keys']=[0]
        self.assertEqual(self.p['actions'][0]['targets']['keys'],[10])
        self.assertEqual(resolve_profile('a'*64,self.p,selected=dup)['id'],'custom')
        dup['releaseSHA256']='b'*64
        with self.assertRaises(ValueError):resolve_profile('a'*64,self.p,selected=dup)
        for change in ('key','reserved','duration','duplicate'):
            p=copy.deepcopy(self.p)
            if change=='key':p['actions'][0]['targets']['keys']=[40]
            if change=='reserved':p['bindings'][0]['buttons']=['START','SELECT']
            if change=='duration':p['actions'][0]['frames']=0
            if change=='duplicate':p['bindings'].append(p['bindings'][0])
            with self.subTest(change=change),self.assertRaises(ValueError):validate_profile(p)
    def test_chord_priority_and_profile_swap(self):
        self.p['bindings'].append({'buttons':['A','B'],'layer':0,'action':'up'})
        r=InputRouter(self.p);r.take('GAME');r.update([]);r.update(['A','B'])
        self.assertEqual(r.matrix()[2],1);self.assertEqual(r.matrix()[7],0)
        r.replace_profile(self.p);self.assertEqual(r.matrix(),[0]*8)
    def test_joystick_shifts_and_single_escape(self):
        self.p['joystickMode']='kempston';self.p['actions'][4]['targets']={'keys':[0,36],'joystick':['FIRE']}
        self.p['escape']={'buttons':['L'],'holdFrames':18}
        r=InputRouter(self.p);r.take('GAME');r.update([]);r.update(['A'])
        self.assertEqual(r.matrix()[0],1);self.assertEqual(r.matrix()[7],2);self.assertEqual(r.joystick(),{'FIRE'})
        for _ in range(18):r.update(['A','L'])
        self.assertEqual(r.owner,'LIVE_TRAY');self.assertFalse(r.joystick());self.assertEqual(r.matrix(),[0]*8)
    def test_rebinding_source_cancels_old_timer(self):
        self.p['actions'][4].update(behavior='pulse',frames=1)
        r=InputRouter(self.p);r.take('LIVE_TRAY');r.action('tray','fire');r.action('tray','up');r.update([])
        self.assertEqual(r.matrix()[2],1);self.assertEqual(r.matrix()[7],0)

if __name__=='__main__':unittest.main()
