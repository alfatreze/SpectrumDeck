#!/usr/bin/env python3
"""Bind the native PAD receiver publication boundary to V9 mapped clocks."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    raw = ROOT / 'build/diagnostic-map-v9-retrieved'
    status = json.loads((raw / 'clock-review/status.json').read_text())
    assert status['state'] == 'completed'
    for n, h in status['reportSHA256'].items():
        assert sha(raw / n) == h, n
    clocks = {}
    for line in (raw / 'clock-review/register-clock-sources.txt').read_text().splitlines():
        m = re.fullmatch(r'REGISTER_CLOCK (.*?) (.*)', line)
        if m and m[1].strip('{}').startswith('io_pad_controller:ipm|'):
            clocks[m[1].strip('{}')] = m[2].strip('{}')
    assert len(clocks) == 230 and set(clocks.values()) == {'clk_74a'}
    keys = {n for n in clocks if '|cont1_key[' in n}
    assert keys == {f'io_pad_controller:ipm|cont1_key[{i}]' for i in range(32)}
    stages = {f'io_pad_controller:ipm|synch_3:s01|{leaf}[0]'
              for leaf in ['stage_1', 'stage_2', 'o', 'stage_3']}
    assert stages <= clocks.keys()
    pad = ROOT / 'src/fpga/apf/io_pad_controller.v'
    text = pad.read_text()
    assert text.count('cont1_key <= rx_word;') == 1
    assert 'if(rx_word_done) begin' in text and 'rx_word <= rx_word_shift;' in text
    assert 'localparam  BITLEN = 60;' in text
    assert '(BITLEN/2-4): begin' in text
    assert 'rx_word_shift <= {rx_word_shift[30:0], pad_1wire_s};' in text
    policy = ROOT / 'src/companion/diagnostic_input.c'
    assert 'input->armed=false;' in policy.read_text() and 'if(!buttons)input->armed=true;' in policy.read_text()
    sources = [pad, ROOT / 'src/fpga/apf/common.v', ROOT / 'src/fpga/core/companion_diagnostic_pad.sv', policy,
               ROOT / 'src/fpga/diagnostic/companion_diagnostic_core_body.svh', Path(__file__)]
    record = {
        'state': 'source-and-map-PAD-word-boundary-reviewed-not-pin-proven',
        'mappedNativePADRegisters': len(clocks), 'clock': 'clk_74a',
        'coherentKeyBits': len(keys), 'inputSynchronizerNodes': sorted(stages),
        'receiverBitLengthParentCycles': 60, 'sampleCounterValueAfterSynchronizedFallingEdge': 26,
        'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in sources},
        'clockReviewStatusSHA256': sha(raw / 'clock-review/status.json'),
        'findings': [
            'Original receiver shifts synchronized pin levels and publishes rx_word only at word completion; cont1_key receives the complete32bit word on one bridge edge.',
            'Diagnostic mailbox receives full cont1_key including type bits, then coalesces changes. A coherent word is not an event queue or a guaranteed minimum tap duration.',
            'Original PAD warm reset changes protocol state but does not explicitly clear published cont1_key. Diagnostic input policy starts disarmed and requires neutral before accepting button edges.',
            'Original timeout/poll counters are not all explicitly cleared by reset. A four-state unseeded cold-start simulation requires a justified FPGA power-up model; do not secretly seed acquired state to claim startup proof.'
        ],
        'nextProof': 'Drive original PAD TX/RX pins with an independent host responder, verify command/12word publication/type retention/timeout and warm-reset behavior; state the counter power-up assumption explicitly. Keep native receiver and downstream mailbox proof boundaries separate.',
        'limits': 'Source predicates and mapped-clock ownership only. No native PAD serial simulation, external pulse-width guarantee, analog metastability, output-enable turnaround, fitted timing or device qualification. No pin exclusions or guessed delays.'}
    (ROOT / 'research/companion/diagnostic-target/v9-pad-boundary-review.json').write_text(json.dumps(record, indent=2) + '\n')
    print('PAD boundary:230registers/32keybits on clk74a; pin-level proof and power-up model remain')


if __name__ == '__main__':
    main()
