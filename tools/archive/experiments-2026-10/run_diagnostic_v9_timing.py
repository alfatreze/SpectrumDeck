#!/usr/bin/env python3
"""Execute two source-guarded, in-memory-only V9 timing experiments."""
import argparse
import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--quartus-bin', required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    inputs = json.loads((root / 'inputs.json').read_text())
    assert json.loads((root / 'analysis/status.json').read_text())['state'] == 'completed'
    spec = json.loads((root / 'v9-timing-preparation.json').read_text())
    def verify():
        for n, h in inputs.items():
            assert sha(root / 'project' / n) == h, n
        for n, h in spec['scriptSHA256'].items():
            assert sha(root / n) == h, n
    verify()
    for variant in ['v9-mailboxes', 'v9-mailboxes-reset']:
        output = root / variant
        output.mkdir(exist_ok=False)
        start = time.monotonic()
        status = {'state': 'running', 'variant': variant,
                  'startedAtUTC': datetime.now(timezone.utc).isoformat(),
                  'inputManifestSHA256': sha(root / 'inputs.json'),
                  'mapStatusSHA256': sha(root / 'analysis/status.json'),
                  'preparationSHA256': sha(root / 'v9-timing-preparation.json'),
                  'scriptSHA256': sha(root / (variant + '.tcl')),
                  'runnerSHA256': sha(Path(__file__))}
        def save():
            (output / 'status.json').write_text(json.dumps(status, indent=2) + '\n')
        save()
        try:
            with (output / 'audit.log').open('w') as log:
                subprocess.run([str(args.quartus_bin / 'quartus_sta'), '-t', str(root / (variant + '.tcl'))],
                               cwd=root / 'project', stdout=log, stderr=subprocess.STDOUT, check=True)
            verify()
            status['state'] = 'completed-diagnostic-only-not-adopted'
        except Exception as error:
            status.update(state='failed', error=str(error))
        status.update(elapsedSeconds=round(time.monotonic() - start, 2),
                      completedAtUTC=datetime.now(timezone.utc).isoformat(),
                      reportSHA256={p.name: sha(p) for p in output.iterdir() if p.is_file() and p.name != 'status.json'})
        save()
        print(json.dumps(status), flush=True)
        if status['state'] == 'failed':
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
