#!/usr/bin/env python3
"""Trace standalone mapped clock consumers against unchanged exported inputs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--quartus-bin', required=True, type=Path)
    parser.add_argument('--scope', choices=['clocks', 'payload', 'payload-age'], default='clocks')
    args = parser.parse_args()
    root = args.root.resolve()
    prior = json.loads((root / 'analysis/status.json').read_text())
    expected = json.loads((root / 'inputs.json').read_text())
    if prior['state'] != 'completed':
        review = json.loads((root / 'analysis-input-review.json').read_text())
        assert review['state'] == 'completed-after-exact-version-metadata-review'
        assert review['originalFlowStatusSHA256'] == sha(root / 'analysis/status.json')
        expected = review['acceptedInputSHA256']
    def verify():
        for n, h in expected.items():
            assert sha(root / 'project' / n) == h, 'Frozen input drift: ' + n
    verify()
    age = None
    if args.scope == 'payload-age':
        age = json.loads((root / 'payload-capture-age-results.json').read_text())
        assert age['state'] == 'passed-actual-controller-capture-age-and-negative-probe'
        assert age['sourceSHA256']['candidate'] == sha(root / 'project/core/companion_payload_buffer.sv'), 'Age proof source mismatch'
    output = root / ('payload-age-review' if args.scope == 'payload-age' else 'payload-review' if args.scope == 'payload' else 'clock-review')
    output.mkdir(exist_ok=False)
    script = Path(__file__).with_name('audit_diagnostic_payload_age_proposal.tcl' if args.scope == 'payload-age' else 'audit_diagnostic_payload_timing.tcl' if args.scope == 'payload' else 'audit_diagnostic_clock_sources.tcl')
    record = {'state': 'running', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'inputManifestSHA256': sha(root / 'inputs.json'), 'inputCount': len(expected),
              'mapStatusSHA256': sha(root / 'analysis/status.json'),
              'scriptSHA256': sha(script), 'runnerSHA256': sha(Path(__file__)),
              'scope': args.scope,
              'limits': 'Mapped graph or scoped default-corner unplaced payload timing only; memory clock pins, reset/CDC, physical timing and external I/O require separate review'}
    def save():
        (output / 'status.json').write_text(json.dumps(record, indent=2) + '\n')
    save()
    if age is not None:
        record['ageProofSHA256'] = sha(root / 'payload-capture-age-results.json')
        record['qualification'] = 'Diagnostic-only exact length2setup/1hold proposal; no production SDC adoption, no bitmap or write MCP'
    start = time.monotonic()
    try:
        command = [str(args.quartus_bin / 'quartus_sta'), '-t', str(script)]
        record['command'] = command
        with (output / 'audit.log').open('w') as log:
            subprocess.run(command, cwd=root / 'project', stdout=log, stderr=subprocess.STDOUT, check=True)
        verify()
        record['state'] = 'completed'
    except Exception as error:
        record.update(state='failed', error=str(error))
    record.update(completedAtUTC=datetime.now(timezone.utc).isoformat(), elapsedSeconds=round(time.monotonic() - start, 2),
                  reportSHA256={str(p.relative_to(root)): sha(p) for p in output.iterdir() if p.is_file() and p.name != 'status.json'})
    save()
    print(json.dumps(record), flush=True)
    return 0 if record['state'] == 'completed' else 1

if __name__ == '__main__':
    raise SystemExit(main())
