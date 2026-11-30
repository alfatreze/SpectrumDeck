#!/usr/bin/env python3
"""Preserve rejected V10; quote QSF startup targets in a separate V11 export."""
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    evidence = ROOT / 'research/companion/diagnostic-target'
    parent = evidence / 'project-export-v10-results.json'
    prior = json.loads(parent.read_text())
    base = ROOT / 'build/diagnostic-export-v10'
    for n, h in prior['exportSHA256'].items():
        assert sha(base / n) == h, n
    out = ROOT / 'build/diagnostic-export-v11'
    assert not out.exists()
    shutil.copytree(base, out)
    qsf = out / 'project/diagnostic.qsf'
    text = qsf.read_text()
    for target in prior['padStartupAssignments']:
        old = f'-name POWER_UP_LEVEL LOW -to {{{target}}}'
        new = f'-name POWER_UP_LEVEL LOW -to "{target}"'
        assert text.count(old) == 1
        text = text.replace(old, new)
    qsf.write_text(text)
    hashes = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
    changed = [n for n, h in hashes.items() if prior['exportSHA256'].get(n) != h]
    assert changed == ['project/diagnostic.qsf']
    record = {**prior, 'state': 'quoted-QSF-startup-targets-not-mapped',
              'exportSHA256': hashes, 'changedFiles': changed,
              'parentEvidenceSHA256': sha(parent), 'toolSHA256': sha(Path(__file__)),
              'reason': 'V10 map ignored all four target strings including their literal braces. Actual power-up attributes remained dont-care. V11 changes only QSF target quoting; no RTL/reset/SDC change.',
              'gates': ['Read parsed assignment targets before map; exactly four expected strings with no literal braces',
                        'Map no ignored scopes and verify actual startup attributes; do not infer acceptance from map success']}
    (evidence / 'project-export-v11-results.json').write_text(json.dumps(record, indent=2) + '\n')
    print('V11 prepared: four QSF target names quoted; V10 failure preserved')


if __name__ == '__main__':
    main()
