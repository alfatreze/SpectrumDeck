#!/usr/bin/env python3
"""Review V12's scoped mapped experiment without claiming physical closure."""
import hashlib
import json
from pathlib import Path
from review_diagnostic_mailbox_proposal import paths

ROOT = Path(__file__).resolve().parents[1]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    root = ROOT / 'build/diagnostic-map-v12-retrieved'
    raw = root / 'v12-combined'
    evidence = ROOT / 'research/companion/diagnostic-target'
    prep_path = evidence / 'v12-combined-timing-preparation.json'
    prep = json.loads(prep_path.read_text())
    status = json.loads((raw / 'status.json').read_text())
    assert status['state'] == 'completed-diagnostic-only-not-adopted'
    assert status['preparationSHA256'] == sha(prep_path)
    assert status['scriptSHA256'] == prep['scriptSHA256'] == sha(root / 'v12-combined.tcl')
    assert prep['inputManifestSHA256'] == sha(root / 'inputs.json')
    for n, h in status['reportSHA256'].items():
        assert sha(raw / n) == h, n
    for n, h in json.loads((root / 'inputs.json').read_text()).items():
        assert sha(root / 'project' / n) == h, n
    bundles = []
    for item in prep['mailboxes']:
        i = item['reportIndex']
        setup = paths(raw / f'bundle-{i}-setup.rpt')
        hold = paths(raw / f'bundle-{i}-hold.rpt')
        assert setup and not hold, item['scope']
        assert {float(p['relationshipNs']) for p in setup} == {item['clockAwareMaxNs']}
        for p in setup:
            assert p['from'].startswith(item['scope'] + '|held_data[')
            assert p['to'].startswith(item['scope'] + '|dst_data[')
            assert p['launchClock'] == item['sourceClock'] and p['latchClock'] == item['destinationClock']
        bundles.append({**item, 'minimumReportedSetupNs': min(float(p['slackNs']) for p in setup),
                        'paths': setup, 'hold': 'Excluded under protocol contract; not measured positive hold slack.'})
    reset = (raw / 'reset-scopes.txt').read_text().splitlines()
    assert set(reset) == {f'ic|{d}_release|release_pipe[{i}]|clrn' for d in ('cpu','pixel') for i in range(3)}
    scope_text = (raw / 'scopes.txt').read_text()
    assert scope_text.count('SCOPE ') == 9
    payload_scope = (raw / 'payload-scopes.txt').read_text().splitlines()
    assert len(payload_scope) == 85  # 9 length + 12 result + 64 bitmap
    selected = {}
    for group in ('capture','length','bitmap'):
        selected[group] = {}
        for check in ('setup','hold'):
            ps = paths(raw / f'{group}-{check}.rpt')
            assert ps
            selected[group][check] = {'minimumReportedSlackNs': min(float(p['slackNs']) for p in ps), 'paths': ps}
    assert {float(p['relationshipNs']) for p in selected['length']['setup']['paths']} == {26.936}
    assert {float(p['relationshipNs']) for p in selected['length']['hold']['paths']} == {0.0}
    assert {float(p['relationshipNs']) for p in selected['bitmap']['setup']['paths']} == {13.468}
    write = paths(raw / 'length-to-write-setup.rpt')
    assert write and {float(p['relationshipNs']) for p in write} == {13.468}
    ordinary = {}
    for group in ('synchronous-bundle','synchronous-command','cpu-chain','pixel-chain'):
        ordinary[group] = {}
        for check in ('setup','hold'):
            ps = paths(raw / f'{group}-{check}.rpt')
            assert ps
            ordinary[group][check] = {'minimumReportedSlackNs': min(float(p['slackNs']) for p in ps), 'paths': ps}
    constraints = (raw / 'constraints.rpt').read_text()
    counts = {c: sum(line.lstrip().startswith('; ' + c + ' ') for line in constraints.splitlines())
              for c in ('set_false_path','set_max_delay','set_multicycle_path')}
    assert counts == {'set_false_path':29, 'set_max_delay':9, 'set_multicycle_path':2}, counts
    globals_ = {c: paths(raw / f'global-{c}.rpt') for c in ('setup','hold','recovery','removal')}
    assert all(globals_.values())
    result = {'state':'verified-V12-scoped-mapped-proposal-not-adopted', 'status':status,
              'mailboxes':bundles, 'resetClearPins':reset, 'effectiveConstraintCounts':counts,
              'selectedPayload':selected, 'ordinaryLengthToWrite':write, 'ordinaryGroups':ordinary,
              'globalMinimumReportedSlackNs':{c:min(float(p['slackNs']) for p in ps) for c,ps in globals_.items()},
              'globalWorstPaths':{c:ps[:3] for c,ps in globals_.items()},
              'reviewToolSHA256':sha(Path(__file__)),
              'limits':'Default Slow85 unplaced experiment. Clock-aware maximum delays retain clock latency. No frozen SDC adoption, physical CDC/metastability/PLL/routing/packing/all-corner/I/O acceptance, SPI exception, fit or device test.'}
    (evidence / 'v12-combined-timing-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['globalMinimumReportedSlackNs'])

if __name__ == '__main__':
    main()
