#!/usr/bin/env python3
"""Map a frozen standalone diagnostic project and collect strict post-map reports.

Never runs fit or assembly. Reports are diagnostic estimates, not acceptance.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quartus-bin', required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    project = root / 'project'
    output = root / 'analysis'
    output.mkdir(exist_ok=True)
    expected = json.loads((root / 'inputs.json').read_text())
    def verify():
        for name, digest in expected.items():
            if sha(project / name) != digest:
                raise RuntimeError('Frozen input changed: ' + name)
    status = {'state': 'running', 'driverPID': os.getpid(),
              'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'scope': 'map and strict post-map reports only', 'completedStages': [],
              'inputCount': len(expected), 'inputManifestSHA256': sha(root / 'inputs.json'),
              'runnerSHA256': sha(Path(__file__)),
              'limits': 'Unplaced estimates; no physical timing, CDC, I/O, packing or device qualification'}
    def save():
        temporary = output / 'status.tmp'
        temporary.write_text(json.dumps(status, indent=2) + '\n')
        temporary.replace(output / 'status.json')
    start = time.monotonic()
    try:
        verify()
        for stage, command in [
            ('map', [str(args.quartus_bin / 'quartus_map'), 'diagnostic']),
            ('post-map', [str(args.quartus_bin / 'quartus_sta'), '-t', '../audit.tcl'])]:
            status['activeStage'] = stage
            status.setdefault('commands', {})[stage] = command
            save()
            with (output / (stage + '.log')).open('w') as log:
                subprocess.run(command, cwd=project, stdout=log, stderr=subprocess.STDOUT, check=True)
            verify()
            status['completedStages'].append(stage)
        status['state'] = 'completed'
    except Exception as error:
        status.update(state='failed', error=str(error))
    status.update(completedAtUTC=datetime.now(timezone.utc).isoformat(),
                  elapsedSeconds=round(time.monotonic() - start, 2))
    status['reportSHA256'] = {str(p.relative_to(root)): sha(p)
                              for folder in [output, project / 'output_files']
                              for p in folder.rglob('*') if p.is_file() and p.suffix in {'.rpt', '.summary', '.log'}}
    save()
    print(json.dumps(status), flush=True)
    return 0 if status['state'] == 'completed' else 1

if __name__ == '__main__':
    raise SystemExit(main())
