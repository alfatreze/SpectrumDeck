#!/usr/bin/env python3
import argparse,json,hashlib,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--level-negative',action='store_true');args=p.parse_args()
 out=ROOT/'build'/('companion-lifecycle-pulse-negative' if args.level_negative else 'companion-lifecycle-pulse-test');out.mkdir(parents=True,exist_ok=True)
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/'tests/tb_companion_lifecycle_pulse.sv').read_bytes())
 source=ROOT/('build/companion-lifecycle-level-reference/lifecycle-at-run.sv' if args.level_negative else 'src/fpga/core/companion_diagnostic_lifecycle.sv')
 run=subprocess.run(['iverilog','-g2012',*(['-DLEVEL_REFERENCE'] if args.level_negative else []),'-s','tb_companion_lifecycle_pulse','-o',str(out/'test.vvp'),str(fixture),str(source),'src/fpga/core/cdc_mailbox.sv'],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],cwd=out,capture_output=True,text=True);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.level_negative:assert run.returncode and 'short Reset Enter lost' in run.stdout,run.stdout
 else:assert not run.returncode and 'PASS source-clock' in run.stdout,run.stdout
 names=['tests/tb_companion_lifecycle_pulse.sv','tools/test_companion_lifecycle_pulse.py','src/fpga/core/cdc_mailbox.sv',str(source.relative_to(ROOT))]
 record={'state':'expected-counterexample' if args.level_negative else 'passed','result':run.stdout,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.sv','.log']},'qualification':'Unequal ideal clocks, actual cdc_mailbox and lifecycle policy, source-clock single-cycle Stop between CPU edges plus early Run, modeled front_idle. Not physical CDC/metastability/all phases/fullCPU occupied reset/host/Pocket proof.'}
 (ROOT/'research/companion/diagnostic-target'/('lifecycle-pulse-negative-results.json' if args.level_negative else 'lifecycle-pulse-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()
