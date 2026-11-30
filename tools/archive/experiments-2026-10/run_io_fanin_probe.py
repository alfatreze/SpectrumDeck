#!/usr/bin/env python3
"""Read-only mapped I/O fan-in probe with frozen input and output hashes."""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate-root', required=True, type=Path)
    p.add_argument('--quartus-bin', required=True, type=Path)
    p.add_argument('--probe', required=True, type=Path)
    p.add_argument('--output-dir', required=True, type=Path)
    a = p.parse_args()
    root = a.candidate_root.resolve()
    out = a.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out/'status.json').exists():
        raise RuntimeError('Preserve prior probe output; choose a new output directory')
    manifest = json.loads((root/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
    before = {s: digest(root/s) for s in manifest}
    record = {'state': 'running', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'qualification': 'Mapped fan-in classification only; no fitted I/O timing or exceptions',
              'probeSHA256': digest(a.probe)}
    def save():
        (out/'status.json').write_text(json.dumps(record, indent=2)+'\n')
    save()
    try:
        if any(before[s] != manifest[s] for s in manifest if s != 'src/fpga/ap_core.qsf'):
            raise RuntimeError('Frozen inputs changed before probe')
        with (out/'timequest.log').open('w') as log:
            subprocess.run([str(a.quartus_bin/'quartus_sta'), '-t', str(a.probe.resolve())],
                           cwd=root/'src/fpga', stdout=log, stderr=subprocess.STDOUT, check=True)
        after = {s: digest(root/s) for s in manifest}
        if before != after:
            raise RuntimeError('Frozen inputs changed during probe')
        record.update(unchangedInputs=len(before), inputSHA256=after)
        if 'Ignored filter' in (out/'timequest.log').read_text():
            raise RuntimeError('Ignored endpoint filter')
        rows = (out/'fanins.tsv').read_text().splitlines()
        if len(rows) < 2 or rows[0] != 'port\tfanin_count\tfanin_sample':
            raise RuntimeError('Missing mapped fan-in report')
        record.update(state='completed', unchangedInputs=len(before), inputSHA256=after,
                      mappedPortCount=len(rows)-1,
                      reportSHA256={q.name: digest(q) for q in out.iterdir() if q.is_file() and q.name!='status.json'})
    except Exception as exc:
        record.update(state='failed', error=str(exc))
        raise
    finally:
        record['updatedAtUTC'] = datetime.now(timezone.utc).isoformat()
        save()


if __name__ == '__main__':
    main()
