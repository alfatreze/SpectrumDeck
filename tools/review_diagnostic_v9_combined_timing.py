#!/usr/bin/env python3
"""Verify the combined in-memory proposal, including unchanged one-edge groups."""
import hashlib
import json
from pathlib import Path
from review_diagnostic_mailbox_proposal import paths

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    root = ROOT / 'build/diagnostic-map-v9-retrieved'
    raw = root / 'v9-combined'
    evidence = ROOT / 'research/companion/diagnostic-target'
    status = json.loads((raw / 'status.json').read_text())
    assert status['state'] == 'completed-diagnostic-only-not-adopted'
    assert status['preparationSHA256'] == sha(evidence / 'v9-combined-timing-preparation.json')
    for n, h in status['reportSHA256'].items():
        assert sha(raw / n) == h, n
    for n, h in json.loads((root / 'inputs.json').read_text()).items():
        assert sha(root / 'project' / n) == h, n
    selected = {}
    for group in ['capture', 'length', 'bitmap']:
        selected[group] = {}
        for check in ['setup', 'hold']:
            rows = paths(raw / f'{group}-{check}.rpt')
            assert rows, (group, check)
            selected[group][check] = {'minimumReportedSlackNs': min(float(p['slackNs']) for p in rows), 'paths': rows}
    assert {float(p['relationshipNs']) for p in selected['length']['setup']['paths']} == {26.936}
    assert {float(p['relationshipNs']) for p in selected['length']['hold']['paths']} == {0.0}
    assert {float(p['relationshipNs']) for p in selected['bitmap']['setup']['paths']} == {13.468}
    write = paths(raw / 'length-to-write-setup.rpt')
    assert write and {float(p['relationshipNs']) for p in write} == {13.468}
    global_paths = {c: paths(raw / f'global-{c}.rpt') for c in ['setup', 'hold', 'recovery', 'removal']}
    result = {'state': 'verified-combined-proposal-not-adopted', 'status': status,
              'selectedPayload': selected, 'ordinaryLengthToWrite': write,
              'globalMinimumReportedSlackNs': {c: min((float(p['slackNs']) for p in ps), default=None) for c, ps in global_paths.items()},
              'globalWorstPaths': {c: ps[:3] for c, ps in global_paths.items()},
              'reviewToolSHA256': sha(Path(__file__)),
              'limits': 'DefaultSlow85 unplaced proposal only. SPI hold remains; external I/O and firmware readiness gates remain. No fit, frozen constraint change or device acceptance.'}
    (evidence / 'v9-combined-timing-results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(result['globalMinimumReportedSlackNs'])


if __name__ == '__main__':
    main()
