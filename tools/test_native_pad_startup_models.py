#!/usr/bin/env python3
"""Finite native PAD startup models for mapped don't-care counters/key state."""
import hashlib
import json
import subprocess
from pathlib import Path
from test_native_pad_serial import adapt

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    original = ROOT / 'src/fpga/apf/io_pad_controller.v'
    fixture = ROOT / 'tests/tb_native_pad_serial.sv'
    prior = json.loads((ROOT / 'research/companion/diagnostic-target/native-pad-serial-results.json').read_text())
    for p in [original, fixture, ROOT / 'tools/test_native_pad_serial.py']:
        assert sha(p) == prior['sourceSHA256'][str(p.relative_to(ROOT))]
    out = ROOT / 'build/native-pad-startup-models'
    out.mkdir(exist_ok=False)
    actual = out / 'actual-pad.v'
    actual.write_text(adapt(original.read_text()))
    models = [('near_reset_exit', 0x0ffff0, 0x0ff00, 0x7ff00, 0x10000010),
              ('mixed_counters', 0x154321, 0x01234, 0x34567, 0xf0000000),
              ('pre_report_neutral', 0, 0, 0, 0x10000000)]
    rows = []
    old = 'initial begin dut.rx_timeout=0;dut.auto_poll_cnt=0;dut.heartbeat_cnt=0;end'
    for name, timeout, poll, heartbeat, key in models:
        folder = out / name
        folder.mkdir()
        text = fixture.read_text()
        assert text.count(old) == 1
        text = text.replace(old, f"initial begin dut.rx_timeout=21'h{timeout:x};dut.auto_poll_cnt=16'h{poll:x};dut.heartbeat_cnt=19'h{heartbeat:x};dut.cont1_key=32'h{key:08x};end")
        text = text.replace('explicit3counter-zero power-up model', 'explicit alternative-counter-and-initial-key model')
        marker = f'''initial begin
 wait(reset_n);repeat(30)@(negedge supervisor);
 if(sampled!==32'h{key:08x})$fatal(1,"pre-report key model not observed");
 $display("PRE_REPORT_KEY {key:08x}");
end
'''
        text = text.replace(' initial begin #120000000;', marker + ' initial begin #120000000;')
        generated = folder / 'fixture-at-run.sv'
        generated.write_text(text)
        files = [actual, generated, ROOT / 'src/fpga/apf/common.v', ROOT / 'src/fpga/core/companion_diagnostic_pad.sv', ROOT / 'src/fpga/core/cdc_mailbox.sv']
        c = subprocess.run(['iverilog', '-g2012', '-s', 'tb_native_pad_serial', '-o', str(folder / 'test.vvp'), *map(str, files)], capture_output=True, text=True)
        (folder / 'compile.log').write_text(c.stdout + c.stderr)
        assert c.returncode == 0, c.stdout + c.stderr
        r = subprocess.run(['vvp', str(folder / 'test.vvp')], capture_output=True, text=True, timeout=90)
        (folder / 'run.log').write_text(r.stdout + r.stderr)
        assert r.returncode == 0 and f'PRE_REPORT_KEY {key:08x}' in r.stdout and 'frames=2 checks=26' in r.stdout, r.stdout + r.stderr
        rows.append({'model': name, 'timeoutCounter': timeout, 'pollCounter': poll, 'heartbeatCounter': heartbeat,
                     'initialPublishedKey': key, 'result': r.stdout.strip(),
                     'generatedSHA256': {p.name: sha(p) for p in [generated, folder / 'compile.log', folder / 'run.log']}})
    record = {'state': 'passed-three-finite-PAD-startup-models-pre-report-key-visible', 'models': rows,
              'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in [original, fixture, Path(__file__), ROOT / 'tools/test_native_pad_serial.py', *files[2:]]},
              'actualPADSHA256': sha(actual),
              'finding': 'Alternative counter values still permit the finite native command/report/warm-reset/timeout workload. Initial nonzero/valid-neutral key models cross to supervisor before the first real report: complete-word CDC is not a report-valid flag.',
              'limits': 'Explicit binary startup models for three counters and published key; no acquired FSM/received word/sync state seeded. Not exhaustive initial state, fitted power-up, physical pin or C input-admission proof. Original APF and diagnostic RTL unchanged.'}
    (ROOT / 'research/companion/diagnostic-target/native-pad-startup-model-results.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Three native PAD startup models passed; pre-report key visibility demonstrated')


if __name__ == '__main__':
    main()
