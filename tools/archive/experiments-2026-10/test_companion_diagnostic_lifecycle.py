#!/usr/bin/env python3
"""Diagnostic lifecycle state and actual APF bridge reset-boundary checks."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from prepare_companion_lifetime_bridge import lifetime_bridge
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--early-reset-negative',action='store_true');args=p.parse_args()
 out=ROOT/'build'/('companion-lifecycle-negative' if args.early_reset_negative else 'companion-lifecycle-test');out.mkdir(parents=True,exist_ok=True)
 source=ROOT/'src/fpga/core/companion_diagnostic_lifecycle.sv';text=source.read_text()
 if args.early_reset_negative:
  anchor='else if(front_idle)cpu_run<=0;';assert text.count(anchor)==1;text=text.replace(anchor,'else cpu_run<=0;')
 generated=out/'lifecycle-at-run.sv';generated.write_text(text)
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/'tests/tb_companion_diagnostic_lifecycle.sv').read_bytes())
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_diagnostic_lifecycle','-o',str(out/'test.vvp'),str(fixture),str(generated),'src/fpga/core/cdc_mailbox.sv'],capture_output=True,text=True,cwd=ROOT);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],capture_output=True,text=True,cwd=out);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.early_reset_negative:assert run.returncode and 'occupied reset erased' in run.stdout,run.stdout
 else:assert not run.returncode and 'PASS lifecycle' in run.stdout,run.stdout
 inherited=(ROOT/'src/fpga/core/core_bridge_cmd.v').read_text();derived=lifetime_bridge(inherited)
 # Exact reverse delta: no unrelated APF source/behavior changes.
 from prepare_companion_bridge import derive
 reversed_text=derived.replace('module companion_lifetime_bridge_cmd (\ninput wire diagnostic_lifetime_reset_n,','module companion_core_bridge_cmd (').replace('.async_reset_n(diagnostic_lifetime_reset_n), .reset_n(bridge_reset_n)','.async_reset_n(reset_n), .reset_n(bridge_reset_n)')
 assert reversed_text==derive(inherited)
 (out/'companion_lifetime_bridge_cmd.v').write_text(derived)
 names=['src/fpga/core/companion_diagnostic_lifecycle.sv','src/fpga/core/cdc_mailbox.sv','src/fpga/core/core_bridge_cmd.v','tests/tb_companion_diagnostic_lifecycle.sv','tools/prepare_companion_bridge.py','tools/prepare_companion_lifetime_bridge.py','tools/test_companion_diagnostic_lifecycle.py']
 record={'state':'expected-counterexample' if args.early_reset_negative else 'passed','result':run.stdout,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.sv','.v','.log']},'qualification':'Ideal lifecycle policy with acknowledged command mailbox with modeled full-front-idle; exact reversible diagnostic-only bridge reset separation, not actual composed APF/CPU/occupied-reset proof or physical CDC/device qualification.'}
 (ROOT/'research/companion/diagnostic-target'/('lifecycle-negative-results.json' if args.early_reset_negative else 'lifecycle-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()
