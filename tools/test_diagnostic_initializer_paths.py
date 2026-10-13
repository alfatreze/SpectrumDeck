#!/usr/bin/env python3
"""Check exact exported filename propagation and both complete initializers."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    evidence = ROOT / 'research/companion/diagnostic-target'
    native = json.loads((evidence / 'diagnostic-entrypoint-results.json').read_text())
    export = json.loads((evidence / 'project-export-v4-results.json').read_text())
    base = ROOT / 'build/diagnostic-export-v4'
    for n, h in export['exportSHA256'].items():
        assert sha(base / n) == h, n
    for n, h in native['sourceSHA256'].items():
        assert sha(ROOT / n) == h, n
    raw = ROOT / 'build/diagnostic-entrypoint-test'
    assert sha(raw / 'fixture-at-run.sv') == native['generatedSHA256']['fixture-at-run.sv']
    out = ROOT / 'build/diagnostic-initializer-path-test'
    out.mkdir(exist_ok=False)
    shutil.copytree(base / 'project/diagnostic', out / 'diagnostic')
    for n in ['bridge-at-run.v', 'companion_diagnostic_core_body.svh', 'catalog.hex']:
        assert sha(raw / n) == native['generatedSHA256'][n], n
        shutil.copyfile(raw / n, out / n)
    text = (raw / 'fixture-at-run.sv').read_text()
    old = '.ROM_FILE("firmware.hex"),.FONT_FILE("font.hex")'
    new = '.ROM_FILE("diagnostic/firmware.hex"),.FONT_FILE("diagnostic/font.hex")'
    assert text.count(old) == 1
    checks = ['initial begin #1;',
              f'if(dut.ROM_FILE != "diagnostic/firmware.hex" || $bits(dut.ROM_FILE)!={8 * len("diagnostic/firmware.hex")}) $fatal(1,"ROM parameter truncated");',
              f'if(dut.FONT_FILE != "diagnostic/font.hex" || $bits(dut.FONT_FILE)!={8 * len("diagnostic/font.hex")}) $fatal(1,"FONT parameter truncated");',
              'if(dut.island.ROM_FILE != dut.ROM_FILE || dut.island.rom.MEM_INIT_FILE != dut.ROM_FILE) $fatal(1,"ROM propagation");',
              'if(dut.island.FONT_FILE != dut.FONT_FILE || dut.island.display.FONT_FILE != dut.FONT_FILE) $fatal(1,"FONT propagation");']
    words = (out / 'diagnostic/firmware.hex').read_text().split()
    glyphs = (out / 'diagnostic/font.hex').read_text().split()
    assert len(words) == 4096 and len(glyphs) == 3072
    for i, value in enumerate(words):
        checks.append(f'if(dut.island.rom.mem[{i}] !== 32\'h{value}) $fatal(1,"ROM word {i}");')
    for i, value in enumerate(glyphs):
        checks.append(f'if(dut.island.display.font[{i}] !== 8\'h{value}) $fatal(1,"FONT byte {i}");')
    checks.extend(['$display("PASS exact diagnostic initializer paths: 184/152-bit parameters, 4096 ROM words and 3072 font bytes"); $finish; end'])
    anchor = ' reg clk=0;always #7 clk=~clk;'
    assert text.count(anchor) == 1
    fixture = out / 'fixture-at-run.sv'
    fixture.write_text(text.replace(old, new).replace(anchor, '\n'.join(checks) + '\n' + anchor))
    names = list(native['sourceSHA256'])
    rtl = [n for n in names if n.startswith('src/fpga/core/') and n.endswith(('.sv', '.v')) and n not in ['src/fpga/core/core_bridge_cmd.v', 'src/fpga/core/companion_diagnostic_supervisor.sv']]
    rtl += [n for n in names if n.startswith('src/fpga/diagnostic/') and n.endswith('.sv') and n not in ['src/fpga/diagnostic/companion_diagnostic_clocks.sv', 'src/fpga/diagnostic/companion_diagnostic_core_top.sv']]
    rtl.extend(['src/fpga/apf/common.v', str(base / 'project/core/companion_diagnostic_supervisor.sv'), str(base / 'project/diagnostic/companion_diagnostic_core_top.sv')])
    run = subprocess.run(['iverilog', '-g2012', '-I', str(out), '-s', 'tb_companion_diagnostic_entrypoint', '-o', str(out / 'test.vvp'), str(fixture), str(out / 'bridge-at-run.v'), *dict.fromkeys(rtl)], cwd=ROOT, capture_output=True, text=True)
    (out / 'compile.log').write_text(run.stdout + run.stderr)
    assert run.returncode == 0, run.stderr
    run = subprocess.run(['vvp', '-n', str(out / 'test.vvp')], cwd=out, capture_output=True, text=True, timeout=30)
    (out / 'run.log').write_text(run.stdout + run.stderr)
    assert run.returncode == 0 and 'PASS exact diagnostic initializer paths' in run.stdout, run.stdout + run.stderr
    record = {'state': 'passed-exact-initializer-paths', 'result': run.stdout,
              'exportEvidenceSHA256': sha(evidence / 'project-export-v4-results.json'),
              'toolSHA256': sha(Path(__file__)),
              'generatedSHA256': {p.name: sha(p) for p in out.iterdir() if p.is_file()},
              'limits': 'Icarus parameter propagation and complete initializer values before CPU boot; not vendor memory inference, Quartus width behavior or physical clock/device proof'}
    (evidence / 'initializer-path-results.json').write_text(json.dumps(record, indent=2) + '\n')
    print(run.stdout)

if __name__ == '__main__':
    main()
