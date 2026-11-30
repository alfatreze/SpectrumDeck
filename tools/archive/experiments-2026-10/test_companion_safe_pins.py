#!/usr/bin/env python3
"""Elaborate every inactive pin against explicit template-derived expectations."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--write-negative', action='store_true')
    args = parser.parse_args()
    source = ROOT/'src/fpga/diagnostic/companion_diagnostic_safe_pins.sv'
    text = source.read_text()
    expected = {
        'port_ir_tx': '0', 'port_ir_rx_disable': '1',
        'cart_tran_bank0': "4'hf", 'cart_tran_bank0_dir': '1',
        'cart_tran_pin30': '0', 'cart_tran_pin30_dir': "1'bz",
        'cart_pin30_pwroff_reset': '0', 'cart_tran_pin31': "1'bz",
        'cart_tran_pin31_dir': '0',
        'dram_a': '0', 'dram_ba': '0', 'dram_dq': "16'hzzzz",
        'dram_dqm': "2'b11", 'dram_clk': '0', 'dram_cke': '0',
        'dram_ras_n': '1', 'dram_cas_n': '1', 'dram_we_n': '1',
        'sram_a': '0', 'sram_dq': "16'hzzzz", 'sram_oe_n': '1',
        'sram_we_n': '1', 'sram_ub_n': '1', 'sram_lb_n': '1',
    }
    for bank in (1, 2, 3):
        expected[f'cart_tran_bank{bank}'] = "8'hzz"
        expected[f'cart_tran_bank{bank}_dir'] = '0'
    for pin in ('si', 'so', 'sck', 'sd'):
        expected[f'port_tran_{pin}'] = "1'bz"
        expected[f'port_tran_{pin}_dir'] = '0'
    for chip in (0, 1):
        for suffix in ('a', 'clk', 'cre'):
            expected[f'cram{chip}_{suffix}'] = '0'
        expected[f'cram{chip}_dq'] = "16'hzzzz"
        for suffix in ('adv_n', 'ce0_n', 'ce1_n', 'oe_n', 'we_n', 'ub_n', 'lb_n'):
            expected[f'cram{chip}_{suffix}'] = '1'
    for pin in ('dbg_tx', 'user1', 'aux_sda', 'aux_scl', 'vpll_feed'):
        expected[pin] = "1'bz"
    ports = re.findall(r'^(input|output|inout)\s+wire\s*(\[[^\]]+\])?\s*(\w+)', text, re.M)
    assert {name for direction, width, name in ports if direction != 'input'} == set(expected)
    out = ROOT/'build'/('companion-safe-pins-negative' if args.write_negative else 'companion-safe-pins-test')
    out.mkdir(parents=True, exist_ok=True)
    if args.write_negative:
        anchor = 'assign cram0_we_n = 1;'
        assert text.count(anchor) == 1
        text = text.replace(anchor, 'assign cram0_we_n = 0;')
    candidate = out/'pins-at-run.sv'; candidate.write_text(text)
    declarations = '\n'.join(f'wire {width or ""} {name};' for _, width, name in ports)
    connections = ','.join(f'.{name}({name})' for _, _, name in ports)
    checks = '\n'.join(f'if ({name} !== {value}) $fatal(1,"unsafe pin {name}");' for name, value in expected.items())
    fixture = out/'fixture-at-run.sv'
    fixture.write_text(f'`timescale 1ns/1ps\nmodule tb;\n{declarations}\ncompanion_diagnostic_safe_pins dut({connections});\ninitial begin #1;\n{checks}\n$display("PASS inactive pins: {len(expected)} exact output checks"); $finish; end\nendmodule\n')
    compile_run = subprocess.run(['iverilog','-g2012','-s','tb','-o',str(out/'test.vvp'),str(candidate),str(fixture)], capture_output=True, text=True)
    (out/'compile.log').write_text(compile_run.stdout+compile_run.stderr)
    assert compile_run.returncode == 0, compile_run.stderr
    run = subprocess.run(['vvp','-n',str(out/'test.vvp')], capture_output=True, text=True, timeout=10)
    (out/'run.log').write_text(run.stdout+run.stderr)
    if args.write_negative:
        assert run.returncode and 'unsafe pin cram0_we_n' in run.stdout, run.stdout
    else:
        assert not run.returncode and 'PASS inactive pins' in run.stdout, run.stdout
    record = {'state': 'expected-counterexample' if args.write_negative else 'passed', 'outputChecks': len(expected), 'result': run.stdout,
              'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in (source, Path(__file__).resolve())},
              'generatedSHA256': {p.name: sha(p) for p in (candidate, fixture, out/'compile.log', out/'run.log')},
              'limits': 'Static RTL elaboration/value checks only. No mapped output-enable/pin assignments/electrical/startup/device qualification; component is not yet wired into a physical top.'}
    evidence = ROOT/'research/companion/diagnostic-target'/('safe-pins-negative-results.json' if args.write_negative else 'safe-pins-results.json')
    evidence.write_text(json.dumps(record, indent=2)+'\n')
    print(run.stdout)
if __name__ == '__main__': main()
