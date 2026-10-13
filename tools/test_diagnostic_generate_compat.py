#!/usr/bin/env python3
"""Replay preserved native entrypoint with only explicit RAM generate syntax changed."""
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
    export = json.loads((evidence / 'project-export-v3-results.json').read_text())
    prior = json.loads((evidence / 'project-export-v2-results.json').read_text())
    changes = [n for n, h in export['exportSHA256'].items() if prior['exportSHA256'][n] != h]
    assert changes == ['project/core/companion_diagnostic_supervisor.sv'], changes
    base = ROOT / 'build/diagnostic-export-v3'
    for n, h in export['exportSHA256'].items():
        assert sha(base / n) == h, n
    original = ROOT / 'src/fpga/core/companion_diagnostic_supervisor.sv'
    corrected = base / changes[0]
    text = corrected.read_text().replace('    genvar bank;\n    generate for(bank=0;bank<4;bank=bank+1)begin:workram', '    for(genvar bank=0;bank<4;bank=bank+1)begin:workram').replace('    end endgenerate\n    picorv32 #', '    end\n    picorv32 #')
    assert text == original.read_text()
    native = json.loads((evidence / 'diagnostic-entrypoint-results.json').read_text())
    raw = ROOT / 'build/diagnostic-entrypoint-test'
    for n, h in native['sourceSHA256'].items():
        assert sha(ROOT / n) == h, n
    for n, h in native['generatedSHA256'].items():
        assert sha(raw / n) == h, n
    out = ROOT / 'build/diagnostic-generate-compat-test'
    out.mkdir(exist_ok=False)
    for n in ['fixture-at-run.sv', 'bridge-at-run.v', 'companion_diagnostic_core_body.svh', 'firmware.hex', 'font.hex', 'catalog.hex']:
        shutil.copyfile(raw / n, out / n)
    shutil.copyfile(corrected, out / 'supervisor-at-run.sv')
    names = list(native['sourceSHA256'])
    rtl = [n for n in names if n.startswith('src/fpga/core/') and n.endswith(('.sv', '.v')) and n not in ['src/fpga/core/core_bridge_cmd.v', 'src/fpga/core/companion_diagnostic_supervisor.sv']]
    rtl += [n for n in names if n.startswith('src/fpga/diagnostic/') and n.endswith('.sv') and n != 'src/fpga/diagnostic/companion_diagnostic_clocks.sv']
    rtl.append('src/fpga/apf/common.v')
    command = ['iverilog', '-g2012', '-I', str(out), '-s', 'tb_companion_diagnostic_entrypoint', '-o', str(out / 'test.vvp'), str(out / 'fixture-at-run.sv'), str(out / 'bridge-at-run.v'), str(out / 'supervisor-at-run.sv'), *dict.fromkeys(rtl)]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    (out / 'compile.log').write_text(run.stdout + run.stderr)
    assert run.returncode == 0, run.stderr
    with (out / 'run.log').open('w') as log:
        run = subprocess.run(['vvp', '-i', '-n', str(out / 'test.vvp')], cwd=out, stdout=log, stderr=subprocess.STDOUT, timeout=420)
    result = (out / 'run.log').read_text()
    assert run.returncode == 0 and 'PASS marker-free diagnostic entrypoint/core' in result, result
    for n in ['pixels.hex', 'frame-status.hex']:
        assert sha(out / n) == sha(raw / n), n
    record = {'state': 'passed-native-explicit-generate-replay', 'result': result,
              'changedExportFiles': changes, 'compatibility': export['diagnosticCompatibility'],
              'nativeEvidenceSHA256': sha(evidence / 'diagnostic-entrypoint-results.json'),
              'sourceSHA256': {'tools/test_diagnostic_generate_compat.py': sha(Path(__file__))},
              'generatedSHA256': {p.name: sha(p) for p in out.iterdir() if p.is_file()},
              'limits': 'Same finite native entrypoint ideal-clock/emulated-host proof and exact 230400-pixel/status goldens. Does not qualify Quartus mapping, physical timing, CDC, reset-loss or Pocket/card.'}
    (evidence / 'generate-compat-results.json').write_text(json.dumps(record, indent=2) + '\n')
    print(result)

if __name__ == '__main__':
    main()
