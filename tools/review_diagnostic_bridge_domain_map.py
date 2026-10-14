#!/usr/bin/env python3
"""Verify V9 command capture and startup clock ownership; emit no constraints."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    mapped = json.loads((root / 'analysis/status.json').read_text())
    clocks_status = json.loads((root / 'clock-review/status.json').read_text())
    assert mapped['state'] == clocks_status['state'] == 'completed'
    assert clocks_status['mapStatusSHA256'] == sha(root / 'analysis/status.json')
    inputs = json.loads((root / 'inputs.json').read_text())
    for name, digest in inputs.items():
        assert sha(root / 'project' / name) == digest, name
    for status in [mapped, clocks_status]:
        for name, digest in status['reportSHA256'].items():
            assert sha(root / name) == digest, name
    clocks = {}
    for line in (root / 'clock-review/register-clock-sources.txt').read_text().splitlines():
        match = re.fullmatch(r'REGISTER_CLOCK (.*?) (.*)', line)
        if match:
            clocks[match[1].strip('{}')] = match[2].strip('{}')
    command_prefix = ('companion_diagnostic_core_top:ic|companion_top_bridge_cmd:bridge|'
                      'bridge_mailboxes:transfer|cdc_mailbox:command_box|')
    command = {n.removeprefix(command_prefix): c for n, c in clocks.items()
               if n.startswith(command_prefix)}
    assert command, 'Missing mapped internal APF command mailbox'
    for name in ['request_toggle', 'acknowledge_toggle', 'dst_valid']:
        assert name in command, name
    assert any(n.startswith('held_data[') for n in command)
    assert any(n.startswith('dst_data[') for n in command)
    assert set(command.values()) == {'clk_74a'}, command
    baseline_root = Path(__file__).resolve().parents[1] / 'build/diagnostic-map-v8-retrieved'
    baseline_status = json.loads((baseline_root / 'clock-review/status.json').read_text())
    assert baseline_status['state'] == 'completed'
    for name, digest in baseline_status['reportSHA256'].items():
        assert sha(baseline_root / name) == digest, name
    baseline = {}
    for line in (baseline_root / 'clock-review/register-clock-sources.txt').read_text().splitlines():
        match = re.fullmatch(r'REGISTER_CLOCK (.*?) (.*)', line)
        if match:
            baseline[match[1].strip('{}')] = match[2].strip('{}')
    assert set(baseline) == set(clocks), 'Unexpected mapped register inventory change'
    changed = {n: {'v8': baseline[n], 'v9': clocks[n]} for n in sorted(clocks)
               if baseline[n] != clocks[n]}
    assert len(changed) == 203, len(changed)
    submitted = command_prefix.rsplit('cdc_mailbox:', 1)[0] + 'submitted'
    assert all((n.startswith(command_prefix) or n == submitted) and c['v9'] == 'clk_74a'
               and 'supervisor' in c['v8'] for n, c in changed.items())
    startup_prefix = 'companion_diagnostic_core_top:ic|companion_diagnostic_startup:startup|'
    startup = {n.removeprefix(startup_prefix): c for n, c in clocks.items()
               if n.startswith(startup_prefix)}
    expected = (['cold_ready', 'startup_complete', 'clock_fault'] +
                [f'cold_count[{i}]' for i in range(16)] +
                [f'stable_count[{i}]' for i in range(4)] +
                [f'{kind}_lock_sync[{i}]' for kind in ['supervisor', 'pixel'] for i in range(3)])
    assert set(startup) == set(expected)
    assert set(startup.values()) == {'clk_74a'}
    record = {
        'state': 'mapped-APF-command-mailbox-and-29-startup-registers-on-clk74a',
        'commandRegisterCount': len(command), 'commandRegisterClocks': command,
        'startupRegisterClocks': startup,
        'logicalRegisterCount': len(clocks), 'changedClocksFromV8': changed,
        'baselineClockStatusSHA256': sha(baseline_root / 'clock-review/status.json'),
        'inputCount': len(inputs), 'mapStatusSHA256': sha(root / 'analysis/status.json'),
        'clockStatusSHA256': sha(root / 'clock-review/status.json'),
        'reviewToolSHA256': sha(Path(__file__)),
        'constraintDecision': 'Internal APF command mailbox is synchronous: do not inherit V8 asynchronous exceptions. No constraints emitted.',
        'limits': 'Mapped clock connectivity only; no physical setup/hold, RAM pin, reset/CDC/I/O/packing or device qualification.'}
    args.evidence.write_text(json.dumps(record, indent=2) + '\n')
    print(f'Verified {len(command)} APF command and 29 startup registers on clk_74a')


if __name__ == '__main__':
    main()
