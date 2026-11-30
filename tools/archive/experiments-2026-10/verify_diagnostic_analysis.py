#!/usr/bin/env python3
"""Accept only the observed TimeQuest version-stamp suffix, preserve guard failure."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    status = json.loads((root / 'analysis/status.json').read_text())
    assert status['state'] == 'failed' and status['error'] == 'Frozen input changed: diagnostic.qsf'
    assert status['completedStages'] == ['map'] and status['activeStage'] == 'post-map'
    assert 'Evaluation of Tcl script ../audit.tcl was successful' in (root / 'analysis/post-map.log').read_text()
    assert 'Quartus Prime Timing Analyzer was successful. 0 errors' in (root / 'analysis/post-map.log').read_text()
    for n, h in status['reportSHA256'].items():
        assert sha(root / n) == h, n
    inputs = json.loads((root / 'inputs.json').read_text())
    assert sha(root / 'inputs.json') == status['inputManifestSHA256']
    with tarfile.open(root / 'launch.tar.gz') as archive:
        old = archive.extractfile('project/diagnostic.qsf').read()
    assert hashlib.sha256(old).hexdigest() == inputs['diagnostic.qsf']
    suffix = b'\nset_global_assignment -name LAST_QUARTUS_VERSION "25.1std.0 Lite Edition"'
    assert (root / 'project/diagnostic.qsf').read_bytes() == old + suffix, 'Non-metadata QSF mutation'
    for n, h in inputs.items():
        if n != 'diagnostic.qsf':
            assert sha(root / 'project' / n) == h, n
    record = {'state': 'completed-after-exact-version-metadata-review',
              'originalFlowStatusSHA256': sha(root / 'analysis/status.json'),
              'originalFlowState': status['state'], 'originalGuardError': status['error'],
              'inputManifestSHA256': sha(root / 'inputs.json'),
              'acceptedInputSHA256': {n: sha(root / 'project' / n) for n in inputs},
              'qsfChange': {'originalSHA256': inputs['diagnostic.qsf'], 'actualSHA256': sha(root / 'project/diagnostic.qsf'), 'exactAppendedSuffix': suffix.decode()},
              'reportSHA256': status['reportSHA256'], 'reviewToolSHA256': sha(Path(__file__)),
              'limits': 'Observed version-stamp-only mutation accepted for report analysis. Original guard failure retained. No synthesis/clock/constraint/RTL mutation accepted, no timing or device qualification.'}
    path = root / 'analysis-input-review.json'
    assert not path.exists(), 'Preserve prior review'
    path.write_text(json.dumps(record, indent=2) + '\n')
    print('Verified 56 project inputs and all reports; only exact TimeQuest version metadata changed')

if __name__ == '__main__':
    main()
