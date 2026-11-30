#!/usr/bin/env python3
"""Compose reviewed V9 CDC/reset and exact length-result diagnostic proposals."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    evidence = ROOT / 'research/companion/diagnostic-target'
    raw = ROOT / 'build/diagnostic-map-v9-retrieved'
    inputs = json.loads((raw / 'inputs.json').read_text())
    for name, digest in inputs.items():
        assert sha(raw / 'project' / name) == digest, name
    age_path = evidence / 'payload-capture-age-results.json'
    age = json.loads(age_path.read_text())
    assert age['state'] == 'passed-actual-controller-capture-age-and-negative-probe'
    assert sha(raw / 'project/core/companion_payload_buffer.sv') == age['sourceSHA256']['candidate']
    timing_path = evidence / 'v9-timing-results.json'
    timing = json.loads(timing_path.read_text())
    prior = raw / 'v9-mailboxes-reset.tcl'
    assert sha(prior) == timing['variants']['v9-mailboxes-reset']['status']['scriptSHA256']
    length_script = ROOT / 'tools/audit_diagnostic_payload_age_proposal.tcl'
    text = length_script.read_text()
    block = text[text.index('set sources [get_registers'):text.index('report_sdc -file')]
    assert block.count('set_multicycle_path') == 2
    block = block.replace('../payload-age-review', '../v9-combined')
    base = prior.read_text().replace('../v9-mailboxes-reset', '../v9-combined')
    marker = 'foreach check {setup hold recovery removal}'
    assert base.count(marker) == 1
    combined = base.replace(marker, block + '\n' + marker)
    assert combined.count('set_false_path -from') == 18
    assert combined.count('set_false_path -hold') == 9
    assert combined.count('set_multicycle_path') == 2
    out = ROOT / 'build/diagnostic-v9-combined-proposal'
    out.mkdir(exist_ok=False)
    script = out / 'v9-combined.tcl'
    script.write_text(combined)
    record = {
        'state': 'prepared-not-run-V9-combined-diagnostic-proposal',
        'scriptSHA256': sha(script), 'inputManifestSHA256': sha(raw / 'inputs.json'),
        'parentTimingEvidenceSHA256': sha(timing_path),
        'lengthCaptureProofSHA256': sha(age_path), 'lengthAuditSHA256': sha(length_script),
        'preparationToolSHA256': sha(Path(__file__)),
        'scope': 'Nine async mailboxes, six exact reset-clear pins, length9->result12 setup2/hold1. APF synchronous group, bitmap-result and length-write stay ordinary.',
        'limits': 'Prepared only; no VM timing run, no frozen SDC adoption or fit launch. SPI/PAD/DDIO/I/O and firmware prerequisites remain open.'}
    (evidence / 'v9-combined-timing-preparation.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Combined diagnostic proposal prepared; SPI/I/O gates remain; no job launched')


if __name__ == '__main__':
    main()
