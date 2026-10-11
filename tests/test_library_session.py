import copy
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from catalog import decode_catalog
from library_session import LibrarySession

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.catalog=decode_catalog((ROOT/'fixtures/library-v1/index.bin').read_bytes());self.s=LibrarySession(self.catalog)
    def test_navigation_pages_repeat_and_refresh(self):
        self.s.move(5);identity=self.s.selected_id;self.assertEqual(self.s.page()['first'],5)
        reversed_catalog=copy.deepcopy(self.catalog);reversed_catalog['games'].reverse();self.s.refresh(reversed_catalog);self.assertEqual(self.s.selected_id,identity)
        self.s.move(-100);self.s.update(['DOWN']);first=self.s.selected_id
        for _ in range(17):self.s.update(['DOWN'])
        self.assertEqual(self.s.selected_id,first);self.s.update(['DOWN']);self.assertNotEqual(self.s.selected_id,first)
    def test_search_favorite_and_removed_selection(self):
        self.s.search('CAFÉ');self.assertEqual(self.s.selected()['title'],'Café Espacial');self.s.toggle_favorite();self.s.search('');self.s.set_filter('FAVORITES');self.assertEqual(self.s.page()['total'],1)
        self.s.toggle_favorite();self.assertEqual(self.s.page()['rows'],[]);self.assertIsNone(self.s.selected_id)
        self.s.set_filter('ALL');self.s.refresh({'games':[],'releases':[]});self.assertEqual(self.s.state,'EMPTY')
    def test_fixture_cannot_launch_even_if_qualified(self):
        self.s.qualified.add(self.s.release()['sha256']);self.assertIsNone(self.s.play());self.assertEqual(self.s.state,'DETAILS');self.assertFalse(self.s.commands)
    def qualified(self):
        self.catalog['releases'][0]['formatId']=1;self.s=LibrarySession(self.catalog,[self.catalog['releases'][0]['sha256']])
    def test_launch_completion_and_stop_confirmation(self):
        self.qualified();request=self.s.play();self.assertEqual(self.s.state,'LOADING');self.assertEqual(self.s.guest,'HELD')
        self.assertFalse(self.s.complete(request['sequence']+1,'OK','RUNNING'));self.s.complete(request['sequence'],'OK','RUNNING');self.assertEqual(self.s.state,'GAME')
        self.s.stop_to_library();self.assertEqual(self.s.state,'CONFIRM_STOP');self.assertEqual(self.s.guest,'RUNNING');self.s.back();self.assertEqual(self.s.state,'GAME')
        self.s.stop_to_library(True);sequence=self.s.pending['request']['sequence'];self.s.complete(sequence,'OK','HELD');self.assertEqual(self.s.state,'LIBRARY');self.assertEqual(len(self.s.recent),1)
    def test_cancellation_waits_for_ack(self):
        self.qualified();request=self.s.play();self.s.back();self.assertEqual(self.s.state,'LOADING')
        self.assertFalse(self.s.complete(request['sequence'],'OK','RUNNING'));self.assertTrue(self.s.complete(request['sequence'],'CANCELED','HELD'));self.assertEqual(self.s.state,'LIBRARY')
    def test_native_failure_and_edit_back(self):
        self.s.state='ADVANCED';request=self.s.boot_native();self.s.complete(request['sequence'],'ERROR','UNKNOWN');self.assertEqual(self.s.state,'ERROR');self.assertEqual(self.s.guest,'UNKNOWN')
        self.s.state='LIBRARY';self.s.open_controls();self.s.dirty_controls=True;self.s.back();self.assertEqual(self.s.state,'CONFIRM_DISCARD');self.s.back();self.assertEqual(self.s.state,'CONTROLS')
    def test_timeout_keeps_operation_and_accepts_late_ack(self):
        self.s=LibrarySession(self.catalog,operation_timeout=2);request=self.s.boot_native();self.s.update([]);self.s.update([])
        self.assertEqual(self.s.state,'ERROR');self.assertEqual(self.s.guest,'UNKNOWN');self.assertIsNotNone(self.s.pending)
        with self.assertRaises(ValueError):self.s.boot_native()
        self.s.cancel_operation();self.s.complete(request['sequence'],'CANCELED','HELD');self.assertEqual(self.s.state,'LIBRARY')

if __name__=='__main__':unittest.main()
