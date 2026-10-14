#!/usr/bin/env python3
"""Reconcile V9 I/O gaps with the prior source classification, emit no delays."""
import hashlib
import json
from pathlib import Path
from review_io_coverage import coverage_ports

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    evidence = ROOT / 'research/companion/diagnostic-target'
    prior_path = evidence / 'io-inventory-v6-results.json'
    prior = json.loads(prior_path.read_text())
    raw = ROOT / 'build/diagnostic-map-v9-retrieved'
    status = json.loads((raw / 'analysis/status.json').read_text())
    for name, digest in status['reportSHA256'].items():
        assert sha(raw / name) == digest, name
    coverage = raw / 'analysis/coverage.rpt'
    ports = coverage_ports(coverage.read_text())
    actual = {(direction, n) for direction, names in ports.items() for n in names}
    assert actual == {(r['direction'], r['port']) for r in prior['ports']}
    for name, digest in prior['sourceSHA256'].items():
        assert sha(ROOT / name) == digest, name
    export = json.loads((evidence / 'project-export-v9-results.json').read_text())
    # V9 changes only the already-reviewed internal APF clock/reset binding;
    # safe-pin and APF wrapper sources used by the inventory are unchanged.
    record = {
        'state': 'V9-all218-delay-gap-entries-match-source-classified-inventory',
        'counts': prior['counts'],
        'activePorts': [r for r in prior['ports'] if r['classification'] != 'static-source-constant-or-high-impedance'],
        'coverageSHA256': sha(coverage), 'priorInventorySHA256': sha(prior_path),
        'exportEvidenceSHA256': sha(evidence / 'project-export-v9-results.json'),
        'reviewToolSHA256': sha(Path(__file__)),
        'limits': 'Source classification and exact delay-gap port reconciliation only. 190static/Z entries still need fitted fan-in/OE confirmation;28active entries need external SPI/PAD/video-DDIO/audio timing. No guessed input/output delays, broad exclusions, physical electrical or device acceptance.'}
    (evidence / 'v9-io-inventory-results.json').write_text(json.dumps(record, indent=2) + '\n')
    print('V9:190static/Z and28active entries reconciled; no I/O delays or exclusions invented')


if __name__ == '__main__':
    main()
