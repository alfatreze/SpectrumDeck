import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools'))
from profile_store import ProfileStore,EditSession,GenerationConflict,CAPACITY,HEADER

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=ProfileStore(Path(self.tmp.name)/'saves');self.release='a'*64
        self.profile=json.loads((ROOT/'fixtures/controls/qaop.json').read_text())
    def test_restart_and_fixed_allocation(self):
        session=EditSession(self.store,self.release,self.profile);self.assertTrue(session.save());self.assertEqual(session.status,'Saved')
        generation,overrides=ProfileStore(self.store.directory).load();self.assertEqual(generation,1);self.assertEqual(overrides[self.release]['releaseSHA256'],self.release)
        self.assertEqual((self.store.directory/'overrides-a.bin').stat().st_size,HEADER.size+CAPACITY)
        restored=EditSession(ProfileStore(self.store.directory),self.release)
        self.assertEqual(restored.current,session.current)
    def test_interruption_preserves_previous_and_ram_edits(self):
        session=EditSession(self.store,self.release,self.profile);session.save()
        for stage in ('invalidated','payload-written'):
            edited=copy.deepcopy(session.current);edited['name']='Changed';session.apply(edited)
            def fault(value):
                if value==stage:raise RuntimeError('simulated interrupted write')
            self.assertFalse(session.save(fault));self.assertEqual(session.status,'Session only');self.assertEqual(session.current['name'],'Changed')
            self.assertEqual(self.store.load()[0],1)
        self.assertTrue(session.save());self.assertEqual(self.store.load()[0],2)
    def test_header_commit_and_corrupt_latest_fallback(self):
        self.store.save({self.release:self.profile},0)
        def fault(value):
            if value=='header-written':raise RuntimeError('after commit')
        with self.assertRaises(RuntimeError):self.store.save({self.release:self.profile},1,fault)
        self.assertEqual(self.store.load()[0],2)
        with (self.store.directory/'overrides-b.bin').open('r+b') as f:f.seek(HEADER.size);f.write(b'X')
        self.assertEqual(self.store.load()[0],1)
    def test_generation_conflict_does_not_overwrite(self):
        a=EditSession(self.store,self.release,self.profile);b=EditSession(self.store,self.release,self.profile)
        self.assertTrue(a.save());self.assertFalse(b.save());self.assertIn('expected generation',b.error);self.assertEqual(self.store.load()[0],1)
    def test_edit_undo_cancel_and_separate_releases(self):
        session=EditSession(self.store,self.release,self.profile);edited=copy.deepcopy(session.current);edited['name']='Custom';session.apply(edited)
        session.undo();self.assertEqual(session.current['name'],'QAOP + Space');session.apply(edited);session.cancel();self.assertEqual(session.current['name'],'QAOP + Space')
        session.save();other=EditSession(self.store,'b'*64,self.profile);other.save();self.assertEqual(len(self.store.load()[1]),2)
    def test_invalid_profile_and_symlink_are_rejected(self):
        invalid=copy.deepcopy(self.profile);invalid['actions'][0]['targets']['keys']=[40]
        with self.assertRaises(ValueError):self.store.save({self.release:invalid},0)
        self.store.directory.mkdir(exist_ok=True);(self.store.directory/'overrides-a.bin').symlink_to('/etc/hosts')
        with self.assertRaises(ValueError):self.store.save({self.release:self.profile},0)

if __name__=='__main__':unittest.main()
