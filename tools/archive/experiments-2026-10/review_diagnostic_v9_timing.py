#!/usr/bin/env python3
"""Verify V9 diagnostic timing experiments and preserve ordinary APF paths."""
import hashlib
import json
from pathlib import Path
from review_diagnostic_mailbox_proposal import paths

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    root = ROOT / 'build/diagnostic-map-v9-retrieved'
    evidence = ROOT / 'research/companion/diagnostic-target'
    preparation = evidence / 'v9-timing-preparation.json'
    spec = json.loads(preparation.read_text())
    for n, h in json.loads((root / 'inputs.json').read_text()).items():
        assert sha(root / 'project' / n) == h, n
    variants = {}
    for name in ['v9-mailboxes', 'v9-mailboxes-reset']:
        raw = root / name
        status = json.loads((raw / 'status.json').read_text())
        assert status['state'] == 'completed-diagnostic-only-not-adopted'
        assert status['preparationSHA256'] == sha(preparation)
        assert status['scriptSHA256'] == spec['scriptSHA256'][name + '.tcl']
        for n, h in status['reportSHA256'].items():
            assert sha(raw / n) == h, n
        rows = []
        for i, row in enumerate(spec['mailboxes']):
            # The V8 block number is retained; APF's block4 was removed.
            index = i if i < 4 else i + 1
            setup = paths(raw / f'bundle-{index}-setup.rpt')
            assert setup and not paths(raw / f'bundle-{index}-hold.rpt')
            assert {float(p['relationshipNs']) for p in setup} == {row['clockAwareMaxNs']}
            assert all(p['from'].startswith(row['scope'] + '|held_data[')
                       and p['to'].startswith(row['scope'] + '|dst_data[') for p in setup)
            rows.append({**row, 'minimumReportedSetupNs': min(float(p['slackNs']) for p in setup)})
        ordinary = {}
        for kind in ['bundle', 'command']:
            ordinary[kind] = {}
            for check in ['setup', 'hold']:
                found = paths(raw / f'synchronous-{kind}-{check}.rpt')
                assert found, (kind, check)
                assert all('clk_74a' == p['launchClock'] == p['latchClock'] for p in found)
                ordinary[kind][check] = {'minimumReportedSlackNs': min(float(p['slackNs']) for p in found), 'paths': found}
        global_paths = {c: paths(raw / f'global-{c}.rpt') for c in ['setup', 'hold', 'recovery', 'removal']}
        variants[name] = {'status': status, 'asynchronousMailboxes': rows,
                          'ordinaryAPF': ordinary,
                          'globalMinimumReportedSlackNs': {c: min((float(p['slackNs']) for p in ps), default=None) for c, ps in global_paths.items()},
                          'globalWorstPaths': {c: ps[:3] for c, ps in global_paths.items()}}
        if name.endswith('reset'):
            reset_pins = (raw / 'reset-scopes.txt').read_text().splitlines()
            expected = {f'ic|{domain}_release|release_pipe[{i}]|clrn' for domain in ['cpu', 'pixel'] for i in range(3)}
            assert set(reset_pins) == expected and len(reset_pins) == 6
            chains = {}
            for domain in ['cpu', 'pixel']:
                chains[domain] = {}
                for check in ['setup', 'hold']:
                    found = paths(raw / f'{domain}-chain-{check}.rpt')
                    assert found
                    chains[domain][check] = min(float(p['slackNs']) for p in found)
            variants[name].update(exactResetClearPins=sorted(expected), normallyTimedResetChains=chains)
    result = {'state': 'reviewed-V9-scoped-comparisons-not-adopted', 'variants': variants,
              'preparationSHA256': sha(preparation), 'reviewToolSHA256': sha(Path(__file__)),
              'limits': 'Default Slow85 unplaced subset. Excluded bundle hold/reset clear checks are not positive physical measurements. No SPI or I/O exclusions, no frozen SDC edits, no fit/packing/device acceptance.'}
    (evidence / 'v9-timing-results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({n: v['globalMinimumReportedSlackNs'] for n, v in variants.items()}, indent=2))


if __name__ == '__main__':
    main()
