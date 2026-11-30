#!/usr/bin/env python3
"""Wait for this isolated fit, then collect read-only physical audits. No assembly."""
import argparse, hashlib, json, subprocess, time
from pathlib import Path
from datetime import datetime, timezone


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    root = parser.parse_args().root.resolve()
    while True:
        fit = json.loads((root / 'stage-fit/status.json').read_text())
        if fit['state'] != 'running':
            break
        time.sleep(10)
    assert fit['state'] == 'completed', fit
    expected = json.loads((root / 'inputs.json').read_text())
    def verify():
        for name, digest in expected.items():
            assert sha(root / 'project' / name) == digest, name
    verify()
    stage = root / 'physical-audit'
    stage.mkdir()
    record = {'state': 'running', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'toolSHA256': sha(Path(__file__)), 'inputManifestSHA256': sha(root / 'inputs.json'),
              'limits': 'Read-only collection, no assembly, programming or timing acceptance.'}
    def save():
        (stage / 'status.json').write_text(json.dumps(record, indent=2) + '\n')
    save()
    try:
        processes = subprocess.check_output(['ps', '-eo', 'comm'], text=True).splitlines()
        assert not set(processes) & {'quartus_fit', 'quartus_sta', 'quartus_map', 'quartus_cdb', 'quartus_stp', 'quartus_sh'}
        mem = int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))) * 1024
        assert mem > 1073741824, mem
        record['availableBytesBeforeLaunch'] = mem
        command = ['python3', str(root / 'run_diagnostic_signaltap_stage.py'), '--root', str(root), '--stage', 'timing']
        with (stage / 'timing-worker.log').open('x') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        quartus = Path('/home/taualpha/intelFPGA_lite/25.1std/quartus/bin')
        for executable, script, log_name in [
            ('quartus_cdb', '../audit_diagnostic_signaltap_atoms.tcl', 'atoms.log'),
            ('quartus_sta', '../audit-fitted-clocks.tcl', 'clocks.log'),
        ]:
            with (stage / log_name).open('x') as log:
                subprocess.run([str(quartus / executable), '-t', script], cwd=root / 'project', stdout=log, stderr=subprocess.STDOUT, check=True)
            verify()
        record['state'] = 'collected-requires-review'
    except Exception as error:
        record.update(state='failed-preserved', error=str(error))
    record['completedAtUTC'] = datetime.now(timezone.utc).isoformat()
    record['reportSHA256'] = {
        str(path.relative_to(root)): sha(path)
        for directory in ['physical-audit', 'fitted-review', 'fitted-atoms', 'fitted-clock-review']
        for path in (root / directory).rglob('*') if path.is_file() and path.name != 'status.json'
    }
    save()
    return 0 if record['state'] == 'collected-requires-review' else 1


if __name__ == '__main__':
    raise SystemExit(main())
