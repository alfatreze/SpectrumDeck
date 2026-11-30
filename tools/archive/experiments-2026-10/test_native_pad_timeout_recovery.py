#!/usr/bin/env python3
"""Preserve the original PAD proof and extend it through a post-timeout report."""
import argparse
import json
import subprocess
from pathlib import Path
from test_native_pad_serial import adapt, sha

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--disable-timeout-reset-negative', action='store_true')
    args = parser.parse_args()
    source = ROOT / 'src/fpga/apf/io_pad_controller.v'
    fixture = ROOT / 'tests/tb_native_pad_serial.sv'
    base_tool = ROOT / 'tools/test_native_pad_serial.py'
    prior = json.loads((ROOT / 'research/companion/diagnostic-target/native-pad-serial-results.json').read_text())
    for p in (source, fixture, base_tool):
        assert sha(p) == prior['sourceSHA256'][str(p.relative_to(ROOT))]
    negative = args.disable_timeout_reset_negative
    out = ROOT / ('build/native-pad-timeout-recovery-negative' if negative else 'build/native-pad-timeout-recovery-distinct')
    out.mkdir(exist_ok=False)
    rtl = adapt(source.read_text())
    if negative:
        old = 'rx_timeout <= 0;\n        state <= ST_RESET;'
        assert rtl.count(old) == 1
        rtl = rtl.replace(old, 'rx_timeout <= 0;\n        // NEGATIVE: omit timeout protocol reset')
    actual = out / 'actual-pad.v'
    actual.write_text(rtl)
    text = fixture.read_text()
    # Keep first two golden reports identical, but distinguish the recovered key.
    expression = "(frame ? 32'h00000020:32'h00000010)"
    assert text.count(expression) == 1
    text = text.replace(expression, "((frame+1)*32'h00000010)")
    old = '  if(frames!=2 || checks!=26)$fatal(1,"native PAD coverage");'
    assert text.count(old) == 1
    text = text.replace(old, '''  // A missing response must preserve the last published key. Recovery must
  // acquire the next complete report without a test-driven reset or state seed.
  repeat(20)@(negedge supervisor);
  if(key[0]!==response(1,0) || sampled!==response(1,0))
   $fatal(1,"timeout changed held key");
  fork : recovery_guard
   begin
    wait_poll();
    for(integer n=0;n<12;n=n+1)send_word(response(2,n));
    check_frame(2);
   end
   begin
    repeat(1500000)@(negedge clk);
    $fatal(1,"post-timeout report not acquired");
   end
  join_any
  disable recovery_guard;
  if(timeout!==0 || frames!=3 || checks!=39)$fatal(1,"native PAD recovery coverage");''')
    text = text.replace('PASS native PAD pins:', 'PASS native PAD timeout recovery:')
    generated = out / 'fixture-at-run.sv'
    generated.write_text(text)
    files = [actual, generated, ROOT / 'src/fpga/apf/common.v',
             ROOT / 'src/fpga/core/companion_diagnostic_pad.sv', ROOT / 'src/fpga/core/cdc_mailbox.sv']
    c = subprocess.run(['iverilog', '-g2012', '-s', 'tb_native_pad_serial', '-o', str(out / 'test.vvp'), *map(str, files)], capture_output=True, text=True)
    (out / 'compile.log').write_text(c.stdout + c.stderr)
    assert c.returncode == 0, c.stdout + c.stderr
    r = subprocess.run(['vvp', str(out / 'test.vvp')], capture_output=True, text=True, timeout=90)
    (out / 'run.log').write_text(r.stdout + r.stderr)
    if negative:
        assert r.returncode != 0 and 'post-timeout report not acquired' in r.stdout, r.stdout + r.stderr
    else:
        assert r.returncode == 0 and 'frames=3 checks=39' in r.stdout, r.stdout + r.stderr
    record = {'state': 'expected-timeout-reset-omission-counterexample' if negative else 'passed-native-PAD-timeout-next-report',
              'result': r.stdout.strip(),
              'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in [source, fixture, base_tool, Path(__file__), *files[2:]]},
              'generatedSHA256': {p.name: sha(p) for p in [actual, generated, out / 'compile.log', out / 'run.log']},
              'limits': 'Finite digital no-response timeout then full next report; counters explicitly initialized zero, no acquired protocol state seeded. Warm reset precedes timeout but no reset during recovery. Ideal clocks/symbols; no partial-report, real host pulse, metastability, physical I/O or device claim. Original APF and preserved prior proof unchanged.'}
    name = 'native-pad-timeout-recovery-negative-results.json' if negative else 'native-pad-timeout-recovery-results.json'
    (ROOT / 'research/companion/diagnostic-target' / name).write_text(json.dumps(record, indent=2) + '\n')
    print(r.stdout.strip())


if __name__ == '__main__':
    main()
