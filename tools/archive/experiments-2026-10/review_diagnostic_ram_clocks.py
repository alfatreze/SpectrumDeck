#!/usr/bin/env python3
"""Check all discovered V9 RAM clock pins against the nine mapped memories."""
from collections import Counter
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    raw = ROOT / 'build/diagnostic-map-v9-retrieved'
    status = json.loads((raw / 'v9-ram-clocks/status.json').read_text())
    assert status['state'] == 'completed-mapped-ram-pin-inventory-exact-metadata-review'
    for n, h in status['reportSHA256'].items():
        assert sha(raw / n) == h, n
    suffix = b'\nset_global_assignment -name LAST_QUARTUS_VERSION "25.1std.0 Lite Edition"'
    assert (raw / 'v9-ram-clocks/observed-diagnostic.qsf').read_bytes() == (raw / 'project/diagnostic.qsf').read_bytes() + suffix
    inputs = json.loads((raw / 'inputs.json').read_text())
    for n, h in inputs.items():
        assert sha(raw / 'project' / n) == h, n
    assert sha(ROOT / 'tools/audit_diagnostic_ram_clocks.tcl') == status['scriptSHA256']
    supervisor = 'ic|clocks|supervisor|altera_pll_i|general[2].gpll~PLL_OUTPUT_COUNTER|divclk'
    expected = {}
    for bank in range(2):
        scope = f'ic|island|cpu|cpuregs_rtl_{bank}|auto_generated'
        for port in ['clk0', 'clk1']:
            expected[(scope, port, supervisor)] = 32
    for bank in range(4):
        scope = f'ic|island|workram[{bank}].ram|mem_rtl_0|auto_generated'
        for port in ['clk0', 'clk1']:
            expected[(scope, port, supervisor)] = 8
    expected[('ic|island|rom|mem_rtl_0|auto_generated', 'clk0', supervisor)] = 32
    expected[('ic|bridge|idt|altsyncram_component|auto_generated', 'clk0', 'clk_74a')] = 32
    payload = 'ic|transport|payload|payload|mem_rtl_0|auto_generated'
    expected[(payload, 'clk0', 'clk_74a')] = 32
    expected[(payload, 'clk1', supervisor)] = 32
    counts = Counter()
    pins = {}
    lines = (raw / 'v9-ram-clocks/ram-pins.txt').read_text().splitlines()
    for line in lines[:-1]:
        m = re.fullmatch(r'RAM_CLOCK_PIN (.*?) (\{\{.*\}\}|clk_74a)', line)
        assert m, line
        name, clock = m[1].strip('{}'), m[2].strip('{}')
        assert name not in pins, name
        pins[name] = clock
        counts[(name.split('|ram_block')[0], name.rsplit('|', 1)[1], clock)] += 1
    assert lines[-1] == 'TOTAL 320' and len(pins) == 320
    assert dict(counts) == expected, counts
    assert 'could not be matched with a pin' in (raw / 'ram-clock-worker.log').read_text()
    record = {
        'state': 'verified-320-mapped-RAM-clock-pins-nine-memory-groups',
        'pinCount': len(pins), 'clocks': dict(Counter(pins.values())),
        'ports': [{'scope': s, 'port': p, 'clock': c, 'pinCount': n} for (s, p, c), n in sorted(counts.items())],
        'status': status, 'reviewToolSHA256': sha(Path(__file__)),
        'failureReview': 'Initial nonrecursive wildcard matched no pins; documented -hierarchical query succeeds. Failed first script allowed Quartus to append only the exact version stamp; source/SDC inputs otherwise unchanged and original bytes retained.',
        'limits': 'All discovered mapped RAM atom clock pins, not fitted physical blocks/packing/timing or memory collision semantics. The font still has no RAM Summary row. No I/O or CDC constraint adoption, no device qualification.'}
    (ROOT / 'research/companion/diagnostic-target/v9-ram-clock-results.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Verified 320 RAM clock pins:256supervisor/64bridge across nine mapped memory groups')


if __name__ == '__main__':
    main()
