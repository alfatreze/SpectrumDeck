#!/usr/bin/env python3
"""Exercise production IOCTL FSM and dual-clock RAM over real buffer writes."""
from pathlib import Path
import json, re, subprocess
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'build/bridge-mailbox-test';out.mkdir(parents=True,exist_ok=True)
 subprocess.run(['python3',str(ROOT/'tools/extract_ioctl_test.py')],check=True)
 s=(out/'ioctl-under-test.svh').read_text()
 s=s.replace('module ioctl_under_test(input clk,','module ioctl_buffer_under_test(input clk, clk_sys, clk_74a, bridge_wr, input [31:0] bridge_addr, bridge_wr_data, input')
 s=s.replace(" wire [31:0] bridgeram_rd_data_ioctl=32'h03020100;",' wire [31:0] bridgeram_rd_data_ioctl;')
 core=(ROOT/'src/fpga/core/core_top.sv').read_text()
 a=core.index('bram_block_dp #(',core.index('wire [31:0] bridgeram_rd_data_ioctl;'));b=core.index('\n  );',a)+len('\n  );')
 ram=core[a:b].replace('clk_pico','clk').replace('ce_7mp','clk')
 s=s.replace('\nendmodule\n','\n'+ram+'\nendmodule\n')
 (out/'ioctl-buffer-under-test.sv').write_text(s)
 common=(ROOT/'src/fpga/apf/common.v').read_text();a=common.index('module bram_block_dp #(');b=common.index('endmodule',a)+len('endmodule')
 (out/'actual-bram-block-dp.v').write_text(common[a:b]+'\n')
 exe=out/'bridge-buffer.vvp'
 subprocess.run(['iverilog','-g2012','-s','tb_bridge_buffer','-o',str(exe),str(out/'ioctl-buffer-under-test.sv'),str(out/'actual-bram-block-dp.v'),str(ROOT/'tests/tb_bridge_buffer.sv')],check=True)
 run=subprocess.run(['vvp',str(exe)],capture_output=True,text=True,timeout=60)
 (out/'bridge-buffer.log').write_text(run.stdout+run.stderr)
 if run.returncode or 'PASS ' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 print(run.stdout.strip())
 (out/'bridge-buffer-results.json').write_text(json.dumps({'result':run.stdout.strip(),'limits':['Functional simulation of actual RAM/FSM; not placed timing','Host writes complete before command completion; concurrent overwrite is unsupported','No APF end-to-end or Pocket qualification']},indent=2)+'\n')
if __name__=='__main__':main()
