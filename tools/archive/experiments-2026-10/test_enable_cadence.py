#!/usr/bin/env python3
"""Verify the production registered enables across arbitrary legal turbo changes."""
import hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 core=(ROOT/'src/fpga/core/core_top.sv').read_text()
 a=core.index('always @(posedge clk_sys) begin\n\treg [5:0] counter = 0;')
 b=core.index('\nwire [4:0] turbo_req;',a)
 block=core[a:b].replace('begin\n\treg [5:0] counter','begin : enable_generator\n\treg [5:0] counter',1)
 a=b;b=core.index('\nreg [2:0] speed_req;',a)
 selection=core[a:b].replace('wire [4:0] turbo_req;','reg [4:0] turbo_req;')
 masks=sorted(set(int(x,2) for x in re.findall(r"turbo_req\s*=\s*5'b([01]{5})",selection)))
 initial=re.search(r"reg \[4:0\] turbo = 5'b([01]{5});",core)
 if re.findall(r'\bturbo\s*<=\s*([^;]+);',core)!=['turbo_req']:raise SystemExit('Additional turbo update requires a new cadence proof')
 if not initial or int(initial[1],2) not in masks or any(not mask&1 for mask in masks):raise SystemExit('Enable proof no longer covers turbo initialization/assignments')
 # Exhaust the Boolean separation invariant over every counter value, mask
 # transition and independent CPU enable pair; no assumption of stable turbo.
 pairs=0
 for phase in range(64):
  for before in masks:
   for after in masks:
    for en_before in (0,1):
     for en_after in (0,1):
      first=not(phase&before) and en_before
      second=not(((phase+1)&63)&after) and en_after
      if first and second:raise SystemExit('Adjacent enabled cycles are reachable')
      pairs+=1
 out=ROOT/'build/enable-cadence-test';out.mkdir(parents=True,exist_ok=True)
 header='''module enables_under_test(input clk_sys,input [4:0] turbo,input cpu_en,tape_active,
 input [63:0] status, output reg ce_tape,ce_wd1793,ce_u765,output [4:0] selected);
 reg ce_7mp,ce_7mn,pix_clk,pix_clk_90,ce_cpu_tp,ce_cpu_tn,ce_spi;
 wire vsd_sel=0;
'''
 (out/'enables-under-test.sv').write_text(header+block+selection+'\nassign selected=turbo_req;\nendmodule\n')
 exe=out/'cadence.vvp'
 subprocess.run(['iverilog','-g2012','-s','tb_enable_cadence','-o',str(exe),str(out/'enables-under-test.sv'),str(ROOT/'tests/tb_enable_cadence.sv')],check=True)
 run=subprocess.run(['vvp',str(exe)],text=True,capture_output=True,timeout=20)
 if run.returncode or 'PASS ' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 print(run.stdout.strip())
 record={'sourceSHA256':hashlib.sha256((ROOT/'src/fpga/core/core_top.sv').read_bytes()).hexdigest(),'legalMasks':masks,'exhaustiveAdjacentTransitions':pairs,'simulation':run.stdout.strip(),'limits':['Enable cadence only; no controller arithmetic or guest CPU simulation','No timing exception authorized; sensitization, reset, hold edges and synthesized collections remain separate proofs']}
 (out/'results.json').write_text(json.dumps(record,indent=2)+'\n')
if __name__=='__main__':main()
