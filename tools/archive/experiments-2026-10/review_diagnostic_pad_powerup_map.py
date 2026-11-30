#!/usr/bin/env python3
"""Qualify V11's exact PAD LOW attributes and compare unchanged V9 clocks."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def clock_map(path):
    result = {}
    for line in path.read_text().splitlines():
        match = re.fullmatch(r'REGISTER_CLOCK (.*?) (.*)', line)
        if match:
            result[match[1].strip('{}')] = match[2].strip('{}')
    return result


def main():
    evidence = ROOT / 'research/companion/diagnostic-target'
    raw = ROOT / 'build/diagnostic-map-v11-retrieved'
    baseline = ROOT / 'build/diagnostic-map-v9-retrieved'
    for root in [raw, baseline]:
        for status_name in ['analysis/status.json', 'clock-review/status.json']:
            status = json.loads((root / status_name).read_text())
            assert status['state'] == 'completed'
            for n, h in status['reportSHA256'].items():
                assert sha(root / n) == h, n
        for n, h in json.loads((root / 'inputs.json').read_text()).items():
            assert sha(root / 'project' / n) == h, n
    old = json.loads((baseline / 'inputs.json').read_text())
    new = json.loads((raw / 'inputs.json').read_text())
    assert set(old) == set(new)
    assert [n for n in old if old[n] != new[n]] == ['diagnostic.qsf']
    clocks = clock_map(raw / 'clock-review/register-clock-sources.txt')
    assert clocks == clock_map(baseline / 'clock-review/register-clock-sources.txt')
    assert len(clocks) == 13866
    blocks = re.split(r'(?=^ATOM )', (raw / 'pad-powerup-review/parameters.txt').read_text(), flags=re.M)[1:]
    assert len(blocks) == 86
    counts = Counter()
    for block in blocks:
        match = re.search(r'NAME \{(io_pad_controller:ipm\|(rx_timeout|auto_poll_cnt|heartbeat_cnt|cont1_key)\[\d+\])\} TYPE FF', block)
        assert match, block
        assert 'PARAM BOOL_POWERS_UP 0' in block and 'PARAM BOOL_POWER_UP_DONT_CARE 0' in block
        assert clocks[match[1]] == 'clk_74a'
        counts[match[2]] += 1
    assert dict(counts) == {'rx_timeout': 21, 'auto_poll_cnt': 15, 'heartbeat_cnt': 18, 'cont1_key': 32}
    log = (raw / 'analysis/map.log').read_text()
    assert 'Ignored assignment POWER_UP' not in log
    parser_log = (raw / 'check-targets.log').read_text()
    for field in counts:
        assert f'PARSED_TARGET ipm|{field}* VALUE Low' in parser_log
    mapped = json.loads((evidence / 'map-review-v11.json').read_text())
    prior = json.loads((evidence / 'map-review-v9.json').read_text())
    assert mapped['resources'] == prior['resources'] and mapped['memoryRows'] == prior['memoryRows']
    record = {
        'state': 'qualified-V11-explicit-PAD-counter-key-LOW-in-map',
        'mappedFieldCounts': dict(counts), 'powerUpValue': 0, 'powerUpDontCare': 0,
        'unchangedLogicalRegisterClocks': len(clocks), 'resources': mapped['resources'],
        'mapEvidenceSHA256': sha(evidence / 'map-review-v11.json'),
        'clockStatusSHA256': sha(raw / 'clock-review/status.json'),
        'atomReportSHA256': sha(raw / 'pad-powerup-review/parameters.txt'),
        'toolSHA256': sha(Path(__file__)),
        'limits': 'Mapped initialization retention/connectivity only. Warm reset still retains published key. Actual configuration/fitted reset release and physical pin timing remain unqualified. No new timing exceptions, fit, assembly or Pocket test.'}
    (evidence / 'pad-powerup-map-v11-review.json').write_text(json.dumps(record, indent=2) + '\n')
    print('V11:86PADFF retainLOW/dontcare0; all13866logical clocks/resources/nineRAMrows unchanged')


if __name__ == '__main__':
    main()
