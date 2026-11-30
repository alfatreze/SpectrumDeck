#!/usr/bin/env python3
"""Check real divider/pause RTL and guest enable handoff, not a cloned divider."""
from pathlib import Path
import json
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = 'e1c5b61163b1cc8e4bc75421dc0a64921548ec5b'


def main():
    out = ROOT / 'build/pause-test'
    out.mkdir(parents=True, exist_ok=True)
    current = (ROOT / 'src/fpga/core/core_top.sv').read_text()
    legacy = subprocess.check_output(['git', 'show', BASE + ':src/fpga/core/core_top.sv'], text=True, cwd=ROOT)
    divider = re.search(r'always @\(posedge clk_sys\) begin\s*reg \[5:0\] counter = 0;.*?\nend', current, re.S).group()
    old_pause = re.search(r'always @\(posedge ce_cpu_p\) begin.*?\nend', legacy, re.S).group()
    new_pause = re.search(r'always @\(posedge clk_sys\) begin\s*if \(ce_cpu_p\) pause_z80 <= pause_z80_req;\s*end', current).group()
    modules = []
    for name, block in [('legacy_pause', old_pause), ('candidate_pause', new_pause)]:
        modules.append(f'module {name}(input clk_sys, ce_cpu_p, pause_z80_req, output reg pause_z80 = 0);\n{block}\nendmodule\n')
    modules.append('''module real_divider(input clk_sys, input [4:0] turbo, input cpu_en,
      output reg ce_7mp, ce_7mn, ce_cpu_tp, ce_cpu_tn);
      reg pix_clk, pix_clk_90, ce_tape, ce_wd1793, ce_u765, ce_spi;
      wire [63:0] status = 0;
    ''' + divider + '\nendmodule\n')
    (out / 'pause-under-test.svh').write_text('\n'.join(modules))
    executable = out / 'pause.vvp'
    subprocess.run([shutil.which('iverilog'), '-g2012', '-I', str(out), '-s', 'tb_pause_clock', '-o', str(executable), str(ROOT / 'tests/tb_pause_clock.sv')], check=True)
    result = subprocess.run([shutil.which('vvp'), str(executable)], text=True, capture_output=True, timeout=60)
    (out / 'simulation.log').write_text(result.stdout + result.stderr)
    if result.returncode or 'PASS ' not in result.stdout:
        raise SystemExit(result.stdout + result.stderr)
    report = {'result': result.stdout.strip(), 'limits': ['Guest enable handoff only; T80 instruction execution not simulated', 'Legacy equivalence applies to requests stable before the positive enable', 'Same-enable writes intentionally use a defined next-parent-edge sampling contract', 'No fit or Pocket validation']}
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(result.stdout.strip())


if __name__ == '__main__':
    main()
