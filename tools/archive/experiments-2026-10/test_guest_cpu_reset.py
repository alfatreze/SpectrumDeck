#!/usr/bin/env python3
"""Test extracted production functional-reset wiring and actual snapshot loader."""
import hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'build/guest-cpu-reset-test';out.mkdir(parents=True,exist_ok=True)
 core=(ROOT/'src/fpga/core/core_top.sv').read_text()
 if '.RESET_n(cpu_functional_reset_n)' not in core or '.cpu_reset_ready(cpu_functional_reset_n)' not in core:raise SystemExit('CPU/loader do not consume the qualified functional release')
 a=core.index('wire        cold_reset =');b=core.index('wire        io_wr',a)
 header='''module functional_reset_under_test(input clk_sys,guest_reset_n,init_reset,arch_reset,snap_reset,mmc_reset,plus3,
 input [63:0] status,input [15:0] Fn,input [2:0] mod,output raw_reset,qualified_ready);\n'''
 (out/'functional-reset-under-test.sv').write_text(header+core[a:b]+'\nassign raw_reset=reset;assign qualified_ready=cpu_functional_reset_n;\nendmodule\n')
 snap=(ROOT/'src/fpga/core/snap_loader.sv').read_text().replace('output  [24:0] addr,','output reg [24:0] addr,')
 a=snap.index('assign REG =');b=snap.index('reg [211:0] snap_REG;');c=snap.index('always_comb begin');d=snap.index('reg        hdrv1;');e=snap.index('always_ff @(posedge clk_sys)')
 snap=snap[:a]+snap[b:c]+snap[d:e]+snap[a:b]+snap[c:d]+snap[e:]
 (out/'snapshot-under-test.sv').write_text(snap)
 sources=[ROOT/'src/fpga/core/reset_release.sv',out/'functional-reset-under-test.sv',out/'snapshot-under-test.sv',ROOT/'tests/tb_guest_cpu_reset.sv']
 exe=out/'guest-reset.vvp'
 compile=subprocess.run(['iverilog','-g2012','-s','tb_guest_cpu_reset','-o',str(exe),*map(str,sources)],capture_output=True,text=True)
 (out/'compile.log').write_text(compile.stdout+compile.stderr)
 if compile.returncode:raise SystemExit(compile.stdout+compile.stderr)
 run=subprocess.run(['vvp',str(exe)],cwd=out,capture_output=True,text=True,timeout=60)
 (out/'run.log').write_text(run.stdout+run.stderr)
 if run.returncode or 'PASS ' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 record={'state':'passed','result':run.stdout.strip(),'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'src/fpga/core/core_top.sv',ROOT/'src/fpga/core/reset_release.sv',ROOT/'src/fpga/core/snap_loader.sv',ROOT/'tests/tb_guest_cpu_reset.sv']},'limits':['Actual reset wiring and loader, not placed timing','CPU behavior requires replay of emitted vectors through actual T80 VHDL','No hardware/APF end-to-end qualification']}
 (out/'results.json').write_text(json.dumps(record,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
