#!/usr/bin/env python3
"""Rebind the reviewed mailbox experiment to V9; keep synchronous APF ordinary."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    evidence = ROOT / 'research/companion/diagnostic-target'
    raw = ROOT / 'build/diagnostic-map-v9-retrieved'
    qualified = evidence / 'bridge-domain-map-clock-results.json'
    clocks = json.loads(qualified.read_text())
    assert clocks['state'] == 'mapped-APF-command-mailbox-and-29-startup-registers-on-clk74a'
    assert clocks['mapStatusSHA256'] == sha(raw / 'analysis/status.json')
    prior_path = evidence / 'mailbox-proposal-v2-preparation.json'
    prior = json.loads(prior_path.read_text())
    source = ROOT / 'build/diagnostic-mailbox-hold-proposal/audit-mailboxes-v2.tcl'
    assert sha(source) == prior['scriptSHA256']
    ages = evidence / 'diagnostic-mailbox-age-test-results.json'
    age = json.loads(ages.read_text())
    assert age['state'] == 'passed' and 'HOLD checks=297' in age['result']
    assert sha(raw / 'project/core/cdc_mailbox.sv') == age['sourceSHA256']['src/fpga/core/cdc_mailbox.sv']
    mapped_clocks = {}
    for line in (raw / 'clock-review/register-clock-sources.txt').read_text().splitlines():
        m = re.fullmatch(r'REGISTER_CLOCK (.*?) (.*)', line)
        if m:
            mapped_clocks[m[1].strip('{}')] = m[2].strip('{}')
    sync = [r for r in prior['mailboxes'] if '|cdc_mailbox:command_box' in r['scope']]
    assert len(sync) == 1
    sync = sync[0]
    text = source.read_text()
    blocks = re.split(r'(?=\nset scope \{)', text)
    removed = [b for b in blocks if f"set scope {{{sync['scope']}}}" in b]
    assert len(removed) == 1 and removed[0].count('set_false_path') == 3
    text = text.replace(removed[0], '')
    rows = [r for r in prior['mailboxes'] if r != sync]
    for row in rows:
        scope = row['scope']
        held = {c for n, c in mapped_clocks.items() if n.startswith(scope + '|held_data[')}
        capture = {c for n, c in mapped_clocks.items() if n.startswith(scope + '|dst_data[')}
        assert held == {row['sourceClock']} and capture == {row['destinationClock']}
        assert held != capture, scope
    assert text.count('set_max_delay') == 9
    assert text.count('set_false_path -hold') == 9
    assert text.count('set_false_path -from') == 18
    # These endpoints are observed with no exceptions, not omitted from analysis.
    ordinary = f'''
set scope {{{sync['scope']}}}
set held [checked "${{scope}}|held_data*" {sync['bits']} ""]
set capture [checked "${{scope}}|dst_data*" {sync['bits']} ""]
set all_command [checked "${{scope}}|*" 407 ""]
foreach check {{setup hold}} {{
 report_timing -$check -from $held -to $capture -npaths 5 -detail full_path -file ../mailbox-proposal-v2/synchronous-bundle-$check.rpt
 report_timing -$check -to $all_command -npaths 10 -detail full_path -file ../mailbox-proposal-v2/synchronous-command-$check.rpt
}}
'''
    text = text.replace('close $scopes', ordinary + '\nclose $scopes')
    out = ROOT / 'build/diagnostic-v9-timing-proposal'
    out.mkdir(exist_ok=False)
    text = text.replace('../mailbox-proposal-v2', '../v9-mailboxes')
    (out / 'v9-mailboxes.tcl').write_text(text)
    reset_proof = evidence / 'reset-release-test-results.json'
    reset = json.loads(reset_proof.read_text())
    assert reset['state'] == 'passed'
    assert sha(raw / 'project/core/reset_release.sv') == reset['sourceSHA256']['src/fpga/core/reset_release.sv']
    reset_block = '''
# Only the six asynchronous clear pins of the two reset-release synchronizers.
# No downstream reset consumer or chain data path is excluded.
set reset_scopes [open ../v9-mailboxes-reset/reset-scopes.txt w]
foreach domain {cpu pixel} {
 set pattern "ic|${domain}_release|release_pipe?*?|clrn"
 set pins [get_pins $pattern]
 if {[get_collection_size $pins] != 3} {error "Wrong reset scope $pattern"}
 foreach_in_collection pin $pins {puts $reset_scopes [get_pin_info -name $pin]}
 set_false_path -to $pins
 set chain [get_registers "ic|${domain}_release|release_pipe*"]
 if {[get_collection_size $chain] != 3} {error "Wrong reset chain $domain"}
 foreach check {setup hold} {
  report_timing -$check -from $chain -to $chain -npaths 5 -detail full_path -file ../v9-mailboxes-reset/$domain-chain-$check.rpt
 }
}
close $reset_scopes
'''
    reset_text = text.replace('../v9-mailboxes', '../v9-mailboxes-reset')
    reset_text = reset_text.replace('foreach check {setup hold recovery removal}', reset_block + '\nforeach check {setup hold recovery removal}')
    (out / 'v9-mailboxes-reset.tcl').write_text(reset_text)
    record = {
        'state': 'prepared-V9-nine-asynchronous-mailboxes-one-ordinary-APF-group',
        'mailboxes': rows, 'ordinaryMailbox': sync,
        'controlFirstStageScopes': 18, 'bundleHoldOnlyScopes': 9,
        'resetAsyncClearScopes': 6,
        'scriptSHA256': {p.name: sha(p) for p in out.glob('*.tcl')},
        'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in [Path(__file__), qualified, prior_path, ages, reset_proof]},
        'limits': 'In-memory diagnostic experiments only. Clock-aware maxima retain clock latency, excluded hold is not positive measured hold. No SPI/PLL/I/O/CPU or ordinary APF data exclusions. No physical acceptance or frozen SDC adoption.'}
    (evidence / 'v9-timing-preparation.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Prepared nine asynchronous mailboxes; APF ordinary; separate six-pin reset comparison')


if __name__ == '__main__':
    main()
