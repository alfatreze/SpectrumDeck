#!/usr/bin/env python3
"""Finite control-lateness probe; not an analog synchronizer latency bound."""
import json
import subprocess
from pathlib import Path
from prepare_apf_bridge_sim import adapt
from test_companion_real_bridge import sha

ROOT = Path(__file__).resolve().parents[1]

def main():
    source = ROOT / 'src/fpga/apf/io_bridge_peripheral.v'
    common = ROOT / 'src/fpga/apf/common.v'
    fixture = ROOT / 'tests/tb_companion_real_bridge.sv'
    proof = json.loads((ROOT / 'research/companion/diagnostic-target/spi-data-delay-results.json').read_text())
    for p in (source, common, fixture):
        assert sha(p) == proof['sourceSHA256'][str(p.relative_to(ROOT))]
    out = ROOT / 'build/bridge-spi-control-delay'
    out.mkdir(exist_ok=False)
    rows = []
    for delay in (0, 14, 28, 56, 140):
        folder = out / str(delay)
        folder.mkdir()
        text = adapt(source.read_text())
        old = 'synch_3 s03(rx_byte_done, rx_byte_done_s, clk, rx_byte_done_r);'
        assert text.count(old) == 1
        text = text.replace(old, f'reg delayed_done;\nalways @(rx_byte_done) delayed_done <= #{delay} rx_byte_done;\nsynch_3 s03(delayed_done, rx_byte_done_s, clk, rx_byte_done_r);')
        actual = folder / 'bridge-at-run.v'
        actual.write_text(text)
        test = fixture.read_text()
        # With extreme lateness, byte_time names a newer publication. Retain
        # the independent address/data scoreboard rather than that age guard.
        if delay == 140:
            guard = '   if($realtime-byte_time<5*14)$fatal(1,"SPI byte consumed before synchronized trigger pipeline");'
            assert test.count(guard) == 1
            test = test.replace(guard, '')
        old = '   consumed=consumed+1;'
        assert test.count(old) == 1
        test = test.replace(old, '''   if($realtime-byte_time-28<min_relevant_age)min_relevant_age=$realtime-byte_time-28;
   if($realtime-byte_time-28>max_relevant_age)max_relevant_age=$realtime-byte_time-28;
   consumed=consumed+1;''')
        test = test.replace(' real byte_time=', ' real min_relevant_age=1000000,max_relevant_age=0;\n real byte_time=')
        test = test.replace('  $display("PASS real SPI:', '  $display("RELEVANT_SAMPLE_AGE min=%0.3fns max=%0.3fns",min_relevant_age,max_relevant_age);\n  $display("PASS real SPI:')
        generated = folder / 'fixture-at-run.sv'
        generated.write_text(test)
        c = subprocess.run(['iverilog','-g2012','-s','tb_companion_real_bridge','-o',str(folder/'test.vvp'),str(generated),str(actual),str(common)],capture_output=True,text=True)
        (folder/'compile.log').write_text(c.stdout+c.stderr)
        assert c.returncode == 0, c.stdout+c.stderr
        run = subprocess.run(['vvp','-n',str(folder/'test.vvp')],capture_output=True,text=True,timeout=20)
        (folder/'run.log').write_text(run.stdout+run.stderr)
        if delay == 140:
            assert run.returncode != 0 and any(s in run.stdout for s in ('serial write scoreboard','missing serial write')),run.stdout+run.stderr
        else:
            assert run.returncode == 0 and 'PASS real SPI' in run.stdout,run.stdout+run.stderr
        rows.append({'injectedControlDelayNs':delay,'expectedFailure':delay==140,'result':run.stdout.strip(),
                     'generatedSHA256':{p.name:sha(p) for p in (actual,generated,folder/'compile.log',folder/'run.log')}})
    record = {'state':'passed-finite-control-lateness-and-byte-overwrite-counterexample','cases':rows,
              'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in (source,common,fixture,ROOT/'tools/prepare_apf_bridge_sim.py',Path(__file__))},
              'limits':'Uniform transition-preserving nonblocking delay on done before unchanged synchronizer; byte data unchanged. Ideal14ns bridge/42,70,126ns serial/7offsets. Not metastability, pulse distortion, host timing specification or a maximum safe delay/SDC recommendation. Very late control can select overwritten data; no bounded physical synchronizer latency is claimed.'}
    (ROOT/'research/companion/diagnostic-target/spi-control-delay-results.json').write_text(json.dumps(record,indent=2)+'\n')
    for row in rows:
        print(f"delay={row['injectedControlDelayNs']}ns expectedFailure={row['expectedFailure']}: {row['result']}")

if __name__ == '__main__':
    main()
