#!/usr/bin/env python3
"""Exercise original APF PAD pins with an explicit three-counter startup model."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def adapt(original):
    old = 'inout   reg             pad_1wire,'
    new = 'inout   wire            pad_1wire,'
    assert original.count(old) == 1
    text = original.replace(old, new)
    text = re.sub(r'\bpad_1wire(\s*<=)', r'pad_driver\1', text)
    start = text.index('    reg         reset_tr_n;')
    end = text.index('always @(posedge clk) begin', start)
    declarations = text[start:end]
    text = text[:start] + text[end:]
    anchor = 'always @(posedge clk) begin'
    insertion = 'reg pad_driver;\nassign pad_1wire=pad_driver;\n' + declarations
    text = text.replace(anchor, insertion + anchor, 1)
    reverse = text.replace(insertion + anchor, anchor, 1)
    marker = '// word receive/transmit engine'
    at = reverse.index(marker)
    index = reverse.index(anchor, at)
    reverse = reverse[:index] + declarations + reverse[index:]
    # The removed declarations began after whitespace following the comment;
    # preserve that exact insertion position rather than normalize whitespace.
    before = original.replace(old, new)
    before = re.sub(r'\bpad_1wire(\s*<=)', r'pad_driver\1', before)
    assert text.replace(insertion + anchor, anchor, 1) == before[:start] + before[end:]
    restored = text.replace(insertion + anchor, anchor, 1)
    restored = restored[:start] + declarations + restored[start:]
    restored = restored.replace(new, old)
    restored = re.sub(r'\bpad_driver(\s*<=)', r'pad_1wire\1', restored)
    assert restored == original, 'Unexpected native PAD logic delta'
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--drop-type-negative', action='store_true')
    args = parser.parse_args()
    out = ROOT / ('build/native-pad-serial-type-negative' if args.drop_type_negative else 'build/native-pad-serial-test')
    out.mkdir(exist_ok=False)
    source = ROOT / 'src/fpga/apf/io_pad_controller.v'
    text = adapt(source.read_text())
    if args.drop_type_negative:
        text = text.replace('cont1_key <= rx_word;', "cont1_key <= {4'b0, rx_word[27:0]};")
    generated = out / 'actual-pad.v'
    generated.write_text(text)
    fixture = ROOT / 'tests/tb_native_pad_serial.sv'
    files = [generated, fixture, ROOT / 'src/fpga/apf/common.v',
             ROOT / 'src/fpga/core/companion_diagnostic_pad.sv', ROOT / 'src/fpga/core/cdc_mailbox.sv']
    compile_result = subprocess.run(['iverilog', '-g2012', '-s', 'tb_native_pad_serial', '-o', str(out / 'test.vvp'), *map(str, files)], capture_output=True, text=True)
    (out / 'compile.log').write_text(compile_result.stdout + compile_result.stderr)
    assert compile_result.returncode == 0, compile_result.stdout + compile_result.stderr
    result = subprocess.run(['vvp', str(out / 'test.vvp')], capture_output=True, text=True, timeout=90)
    (out / 'run.log').write_text(result.stdout + result.stderr)
    if args.drop_type_negative:
        assert result.returncode != 0 and 'native PAD key/type mismatch' in result.stdout, result.stdout + result.stderr
    else:
        assert result.returncode == 0 and 'PASS native PAD pins:frames=2 checks=26' in result.stdout, result.stdout + result.stderr
    record = {'state': 'expected-type-loss-counterexample' if args.drop_type_negative else 'passed-native-PAD-pins-with-explicit-counter-startup-model',
              'result': result.stdout.strip(),
              'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in [source, fixture, *files[2:], Path(__file__)]},
              'generatedSHA256': {p.name: sha(p) for p in [generated, out / 'compile.log', out / 'run.log']},
              'limits': 'Original receiver FSM with declaration-only reversible simulator adapter; three free-running counters explicitly start at0. No acquired protocol/word/sync state seeded. Finite ideal14ns bridge/142ns supervisor and60-cycle host symbols; not actual host timing, four-state uninitialized power-up, metastability, fitted I/O or Pocket qualification.'}
    name = 'native-pad-type-negative-results.json' if args.drop_type_negative else 'native-pad-serial-results.json'
    (ROOT / 'research/companion/diagnostic-target' / name).write_text(json.dumps(record, indent=2) + '\n')
    print(result.stdout.strip())


if __name__ == '__main__':
    main()
