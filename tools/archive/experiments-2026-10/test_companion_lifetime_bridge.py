#!/usr/bin/env python3
import hashlib,json,subprocess
from pathlib import Path
from prepare_companion_lifetime_bridge import lifetime_bridge
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/companion-lifetime-bridge-test';out.mkdir(parents=True,exist_ok=True)
 derived=out/'companion_lifetime_bridge_cmd.v';derived.write_text(lifetime_bridge((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text()))
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/'tests/tb_companion_lifetime_bridge.sv').read_bytes())
 names=['src/fpga/core/core_bridge_cmd.v','src/fpga/core/reset_release.sv','src/fpga/core/bridge_mailboxes.sv','src/fpga/core/cdc_mailbox.sv','src/fpga/apf/common.v','tools/prepare_companion_bridge.py','tools/prepare_companion_lifetime_bridge.py','tools/test_companion_lifetime_bridge.py','tests/tb_companion_lifetime_bridge.sv','src/fpga/core/companion_diagnostic_lifecycle.sv']
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_lifetime_bridge','-o',str(out/'test.vvp'),str(fixture),str(derived),*names[1:5],names[-1]],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=20);(out/'run.log').write_text(run.stdout+run.stderr);assert not run.returncode and 'PASS actual APF' in run.stdout,run.stdout+run.stderr
 record={'state':'passed','result':run.stdout,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.sv','.log']},'qualification':'Actual diagnostic-only derived APF command FSM/mailboxes in ideal same-clock fixture, modeled host response and datatable stub. Lifecycle policy composed with actual APF, full-front-idle modeled and withheld beyond local idle; no real broker/payload/CPU execution composition, physical CDC or Pocket/host no-latewrite/occupied fulltop qualification.'}
 (ROOT/'research/companion/diagnostic-target/lifetime-bridge-results.json').write_text(json.dumps(record,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()
