import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from catalog import decode_catalog
from companion_session import CompanionSession
from profile_store import ProfileStore

class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        catalog=decode_catalog((ROOT/'fixtures/library-v1/index.bin').read_bytes());catalog['releases'][0]['formatId']=1
        profile=json.loads((ROOT/'fixtures/controls/qaop.json').read_text())
        self.s=CompanionSession(catalog,profile,ProfileStore(self.tmp.name),[catalog['releases'][0]['sha256']])
    def enter_game(self):
        self.s.update(['A']);request=self.s.library.pending['request'];self.s.complete(request['sequence'],'OK','RUNNING');self.s.update([])
    def enter_tray(self):
        self.enter_game()
        for _ in range(18):self.s.update(['START','SELECT'])
        self.s.update([]);self.assertEqual(self.s.library.state,'LIVE_TRAY')
    def test_launch_neutral_and_escape(self):
        self.enter_game();self.s.update(['A']);self.assertEqual(self.s.guest_inputs()['matrix'][7],1)
        for _ in range(18):self.s.update(['A','START','SELECT'])
        self.assertEqual(self.s.library.state,'LIVE_TRAY');self.assertEqual(self.s.guest_inputs()['matrix'],[0]*8)
        self.s.update(['A']);self.assertEqual(self.s.guest_inputs()['matrix'],[0]*8)
    def test_tray_hold_close_and_stop_confirmation(self):
        self.enter_tray();self.s.update(['A']);self.assertEqual(self.s.guest_inputs()['matrix'][2],1)
        self.s.update([]);self.s.update(['B']);self.assertEqual(self.s.library.state,'GAME');self.assertEqual(self.s.guest_inputs()['matrix'],[0]*8)
        self.s.update([])
        for _ in range(18):self.s.update(['START','SELECT'])
        self.s.update([]);self.s.update(['START']);self.assertEqual(self.s.library.state,'CONFIRM_STOP');self.assertEqual(self.s.library.guest,'RUNNING')
        self.s.update([]);self.s.update(['A']);self.assertEqual(self.s.library.pending['request']['command'],'HOLD_GUEST')
    def test_edit_save_and_discard_without_guest_injection(self):
        self.enter_tray();self.s.update(['Y']);self.s.update([])
        edited=copy.deepcopy(self.s.editor.current);edited['name']='Custom';edited['actions'][0]['targets']['keys']=[0]
        self.s.apply_edit(edited);self.assertEqual(self.s.guest_inputs()['matrix'],[0]*8)
        self.s.update(['START']);self.assertEqual(self.s.editor.status,'Saved');self.s.update([]);self.s.update(['B']);self.assertEqual(self.s.library.state,'LIVE_TRAY')
        self.s.update([]);self.s.update(['Y']);self.s.update([]);edited=copy.deepcopy(self.s.editor.current);edited['name']='Cancel me';self.s.apply_edit(edited)
        self.s.update(['B']);self.assertEqual(self.s.library.state,'CONFIRM_DISCARD');self.s.update([]);self.s.update(['A']);self.assertEqual(self.s.library.state,'LIVE_TRAY')
        self.assertEqual(self.s.router.profile['name'],'Custom')
    def test_save_failure_keeps_session_only_profile(self):
        self.s.edit_controls();edited=copy.deepcopy(self.s.editor.current);edited['name']='Session edit';self.s.apply_edit(edited)
        def fault(stage):
            if stage=='payload-written':raise OSError('disk unavailable')
        self.assertFalse(self.s.save_edit(fault));self.assertEqual(self.s.router.profile['name'],'Session edit');self.assertEqual(self.s.library.notice,'Session only')
        self.s.update([]);self.s.update(['B']);self.s.update([]);self.s.update(['A'])
        self.assertEqual(self.s.router.profile['name'],'QAOP + Space')
    def test_cancel_stop_restores_game_owner_after_neutral(self):
        self.enter_tray();self.s.update(['START']);self.s.update([]);self.s.update(['B'])
        self.assertEqual(self.s.library.state,'GAME');self.assertEqual(self.s.router.owner,'GAME')
        self.s.update(['A']);self.assertEqual(self.s.guest_inputs()['matrix'],[0]*8)
        self.s.update([]);self.s.update(['A']);self.assertEqual(self.s.guest_inputs()['matrix'][7],1)

if __name__=='__main__':unittest.main()
