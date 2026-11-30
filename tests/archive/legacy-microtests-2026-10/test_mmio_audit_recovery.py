"""Audit orchestration regression: no Quartus process is executed."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('mmio_fit_driver', ROOT / 'tools/resume_mmio_fit.py')
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


class AuditRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        for relative in ['tools', 'src/fpga/core', 'src/fpga/apf',
                         'build/quartus', 'build/mmio-fit-review']:
            (self.root / relative).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / 'tools/run_strict_timing_audit.py',
                        self.root / 'tools/run_strict_timing_audit.py')
        shutil.copyfile(ROOT / 'tools/resume_mmio_fit.py', self.root / 'tools/resume_mmio_fit.py')
        (self.root / 'tools/mmio-control-audit.tcl').write_text('''set post_map [expr {[lsearch -exact $quartus(args) {--post-map}] >= 0}]
read_sdc
update_timing_netlist
set report_dir ../../build/timing-audit-mmio-control
check_timing -file $report_dir/coverage.rpt
delete_timing_netlist
''')
        (self.root / 'src/fpga/core/core_constraints.sdc').write_text('create_clock -period 10 clk\nset_multicycle_path 2 -to foo\n')
        (self.root / 'src/fpga/apf/apf_constraints.sdc').write_text('read_sdc "core/core_constraints.sdc"\n')
        for name in ['map', 'mmio-control-audit']:
            (self.root / f'build/quartus/{name}-status.json').write_text('{"state":"completed"}')
        self.original = {'state': 'failed', 'completedStages': ['fit', 'sta'], 'error': 'missing helper'}
        (self.root / 'build/mmio-fit-review/status.json').write_text(json.dumps(self.original))
        self.hashes = self.root / 'hashes.json'
        self.hashes.write_text('{}')

    def run_driver(self, extra):
        argv = ['driver', '--candidate-root', str(self.root), '--quartus-bin', '/unused',
                '--verified-inputs', str(self.hashes), *extra]
        with patch.object(sys, 'argv', argv), patch.object(driver.subprocess, 'run') as run:
            driver.main()
            return run.call_args_list

    def test_missing_dependency_rejected_before_fit(self):
        (self.root / 'tools/run_strict_timing_audit.py').unlink()
        with patch.object(driver.subprocess, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'missing before fit'):
                self.run_driver([])
            run.assert_not_called()
        status = json.loads((self.root / 'build/mmio-fit-review/status.json').read_text())
        self.assertEqual(status['state'], 'failed')
        self.assertEqual(status['completedStages'], [])

    def test_recovery_reuses_fit_and_preserves_failed_status(self):
        dependency = self.root / 'sector/build/quartus'
        dependency.mkdir(parents=True)
        (dependency / 'candidate-flow-status.json').write_text('{"state":"completed"}')
        source = self.root / 'src/fpga/core/core_constraints.sdc'
        before = source.read_bytes()
        calls = self.run_driver(['--audits-only', '--wait-for-flow-root', str(self.root / 'sector')])
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(call.args[0][0] == '/unused/quartus_sta' for call in calls))
        self.assertEqual(json.loads((self.root / 'build/mmio-fit-review/status.json').read_text()), self.original)
        output = self.root / 'build/mmio-fit-review-recovery'
        status = json.loads((output / 'status.json').read_text())
        self.assertEqual(status['state'], 'completed')
        self.assertEqual(status['reusedStages'], ['fit', 'sta'])
        self.assertEqual(status['completedStages'], ['baseline-all-corners', 'strict-all-corners'])
        self.assertEqual(source.read_bytes(), before)
        for mode in ['baseline', 'strict']:
            script = (output / f'{mode}-all-corners.tcl').read_text()
            self.assertIn('foreach model {slow fast}', script)
            self.assertIn('foreach temperature {0 85}', script)
            self.assertIn('cpu_from from {ic|cpu|*}', script)
            self.assertIn('tape_from from {ic|tape|*}', script)
        self.assertNotIn('set_multicycle_path', (output / 'strict-inputs/strict-user.sdc').read_text())

    def test_recovery_refuses_incomplete_fit(self):
        (self.root / 'build/mmio-fit-review/status.json').write_text('{"state":"failed","completedStages":["fit"]}')
        with self.assertRaisesRegex(RuntimeError, 'completed fit and standard STA'):
            self.run_driver(['--audits-only'])
        status = json.loads((self.root / 'build/mmio-fit-review-recovery/status.json').read_text())
        self.assertEqual(status['state'], 'failed')


if __name__ == '__main__':
    unittest.main()
