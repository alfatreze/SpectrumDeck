#!/usr/bin/env python3
"""Rebind the reviewed scoped experiment to V12; never edit frozen SDC."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    evidence = ROOT / 'research/companion/diagnostic-target'
    old = ROOT / 'build/diagnostic-map-v9-retrieved'
    new = ROOT / 'build/diagnostic-map-v12-retrieved'
    manifests = []
    for raw in (old, new):
        inputs = json.loads((raw / 'inputs.json').read_text())
        for name, digest in inputs.items():
            assert sha(raw / 'project' / name) == digest, name
        manifests.append(inputs)
    changed = {n for n in manifests[0] if manifests[0][n] != manifests[1].get(n)}
    assert changed == {'diagnostic.qsf', 'diagnostic/companion_diagnostic_core_body.svh',
                       'diagnostic/firmware.hex', *{'diagnostic/ip/supervisor_pll/spectrumdeck_main_pll.' + s
                                                   for s in ('v', 'qip', 'sopcinfo')}}
    # All protocol, mailbox, reset-release and payload modules are byte-identical.
    protocol = {n: h for n, h in manifests[1].items() if n.startswith(('core/', 'apf/'))}
    assert protocol and all(manifests[0][n] == h for n, h in protocol.items())
    parent = evidence / 'v9-combined-timing-results.json'
    prior = old / 'v9-combined.tcl'
    assert sha(prior) == json.loads(parent.read_text())['status']['scriptSHA256']
    age = evidence / 'payload-capture-age-results.json'
    proof = json.loads(age.read_text())
    assert proof['state'] == 'passed-actual-controller-capture-age-and-negative-probe'
    assert manifests[1]['core/companion_payload_buffer.sv'] == proof['sourceSHA256']['candidate']
    # Bind bounds to actual V12 mapped clock rows, not requested PLL metadata.
    clock_file = new / 'clock-review/clocks.rpt'
    periods = {}
    for line in clock_file.read_text().splitlines():
        fields = [f.strip() for f in line.split(';')[1:-1]]
        if len(fields) > 3 and re.fullmatch(r'\d+\.\d+', fields[2]):
            periods[fields[0]] = float(fields[2])
    inventory = json.loads((evidence / 'mailbox-proposal-v2-preparation.json').read_text())
    mailboxes = []
    for i, item in enumerate(inventory['mailboxes']):
        if i == 4:  # Synchronous APF command mailbox remains ordinary.
            continue
        p = periods[item['destinationClock']]
        mailboxes.append({**item, 'reportIndex': i, 'destinationPeriodNs': p,
                          'clockAwareMaxNs': round(4 * p, 3)})
    assert len(mailboxes) == 9
    cpu = periods['ic|clocks|supervisor|altera_pll_i|general[2].gpll~PLL_OUTPUT_COUNTER|divclk']
    assert cpu == 71.431
    text = prior.read_text().replace('../v9-combined', '../v12-combined')
    assert text.count('571.448') == 12
    text = text.replace('571.448', f'{4 * cpu:.3f}')
    # Keep mailbox and payload scope inventories separately (old experiment overwrote one).
    text = text.replace('set stream [open ../v12-combined/scopes.txt w]',
                        'set stream [open ../v12-combined/payload-scopes.txt w]')
    assert text.count('set_false_path -from') == 18
    assert text.count('set_false_path -hold') == 9
    assert text.count('set_multicycle_path') == 2
    assert text.count('set_false_path -to $pins') == 1
    out = ROOT / 'build/diagnostic-v12-combined-proposal'
    out.mkdir(exist_ok=False)
    script = out / 'v12-combined.tcl'
    script.write_text(text)
    record = {'state': 'prepared-V12-scoped-experiment-not-adopted',
              'scriptSHA256': sha(script), 'inputManifestSHA256': sha(new / 'inputs.json'),
              'parentTimingEvidenceSHA256': sha(parent), 'lengthCaptureProofSHA256': sha(age),
              'mappedClocksSHA256': sha(clock_file), 'unchangedProtocolSHA256': protocol,
              'mailboxes': mailboxes, 'preparationToolSHA256': sha(Path(__file__)),
              'limits': 'Clock-aware bounds retain clock latencies. Exact held-data hold exclusions rely on held-through-ack contract. Default mapped experiment only; no SPI/I/O exception, frozen SDC adoption, fit or device qualification.'}
    (evidence / 'v12-combined-timing-preparation.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Prepared V12: six CPU-destination bounds 285.724ns; other clocks unchanged.')

if __name__ == '__main__':
    main()
