#!/usr/bin/env python3
"""Bounded digital data-delay probes for the original SPI bundled-byte crossing."""
import json
import subprocess
from pathlib import Path
from prepare_apf_bridge_sim import adapt
from test_companion_real_bridge import sha

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = ROOT / 'src/fpga/apf/io_bridge_peripheral.v'
    fixture = ROOT / 'tests/tb_companion_real_bridge.sv'
    original_tool = ROOT / 'tools/test_companion_real_bridge.py'
    prior = json.loads((ROOT / 'research/companion/diagnostic-target/real-bridge-test-results.json').read_text())
    for p in (source, fixture, original_tool):
        assert sha(p) == prior['sourceSHA256'][str(p.relative_to(ROOT))]
    out = ROOT / 'build/bridge-spi-data-delay-final'
    out.mkdir(exist_ok=False)
    rows = []
    for delay in (0, 28, 41, 56):
        folder = out / str(delay)
        folder.mkdir()
        text = adapt(source.read_text())
        old = 'rx_byte_1 <= rx_byte;'
        assert text.count(old) == 1
        text = text.replace(old, 'rx_byte_1 <= delayed_rx_byte;')
        marker = '    reg         rx_byte_done;'
        assert text.count(marker) == 1
        text = text.replace(marker, marker + f'\n    wire [7:0] delayed_rx_byte;\n    assign #{delay} delayed_rx_byte = rx_byte;')
        actual = folder / 'bridge-at-run.v'
        actual.write_text(text)
        test = fixture.read_text()
        # First stage used at parser consumption was sampled two bridge edges ago.
        old = '   consumed=consumed+1;'
        assert test.count(old) == 1
        test = test.replace(old, '''   if($realtime-byte_time-28<min_relevant_age)min_relevant_age=$realtime-byte_time-28;
   consumed=consumed+1;''')
        test = test.replace(' real byte_time=', ' real min_relevant_age=1000000;\n real byte_time=')
        test = test.replace('  $display("PASS real SPI:', '  $display("MIN_RELEVANT_SAMPLE_AGE %0.3fns",min_relevant_age);\n  $display("PASS real SPI:')
        generated = folder / 'fixture-at-run.sv'
        generated.write_text(test)
        c = subprocess.run(['iverilog', '-g2012', '-s', 'tb_companion_real_bridge', '-o', str(folder/'test.vvp'), str(generated), str(actual), str(ROOT/'src/fpga/apf/common.v')], capture_output=True, text=True)
        (folder/'compile.log').write_text(c.stdout+c.stderr)
        assert c.returncode == 0, c.stdout+c.stderr
        r = subprocess.run(['vvp', '-n', str(folder/'test.vvp')], capture_output=True, text=True, timeout=20)
        (folder/'run.log').write_text(r.stdout+r.stderr)
        if delay == 56:
            assert r.returncode != 0 and ('serial write scoreboard' in r.stdout or 'missing serial write' in r.stdout), r.stdout+r.stderr
        else:
            assert r.returncode == 0 and 'PASS real SPI' in r.stdout and 'MIN_RELEVANT_SAMPLE_AGE 44.000ns' in r.stdout, r.stdout+r.stderr
        rows.append({'injectedDataDelayNs': delay, 'expectedFailure': delay == 56, 'result': r.stdout.strip(), 'generatedSHA256': {p.name:sha(p) for p in (actual, generated, folder/'compile.log', folder/'run.log')}})
    record = {'state':'passed-finite-data-delay-envelope-and-late-data-counterexample', 'cases':rows,
              'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in (source, fixture, original_tool, ROOT/'tools/prepare_apf_bridge_sim.py', ROOT/'src/fpga/apf/common.v', Path(__file__))},
              'limits':'Test-only uniform inertial data delays; actual control synchronizer unmodified. Ideal14ns bridge, serial42/70/126ns and seven offsets, no analog metastability/control-route variation/actual host minimum pulse bounds. 41ns passing is not a hardware constraint recommendation. No RTL/SDC/frozen change.'}
    (ROOT/'research/companion/diagnostic-target/spi-data-delay-results.json').write_text(json.dumps(record,indent=2)+'\n')
    for row in rows:
        print(f"delay={row['injectedDataDelayNs']}ns expectedFailure={row['expectedFailure']}: {row['result']}")


if __name__ == '__main__':
    main()
