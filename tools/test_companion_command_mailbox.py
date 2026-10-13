#!/usr/bin/env python3
"""Broker plus coherent tagged command/acceptance crossing preparation."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'build/companion-command-mailbox-test';out.mkdir(parents=True,exist_ok=True)
 
 sources=['src/fpga/core/companion_command_mailbox.sv','src/fpga/core/cdc_mailbox.sv','src/fpga/core/companion_command_broker.sv','tests/tb_companion_command_mailbox.sv','tools/test_companion_command_mailbox.py']
 exe=out/'test.vvp';subprocess.run(['iverilog','-g2012','-s','tb_companion_command_mailbox','-o',str(exe),sources[0],sources[1],sources[2],sources[3]],cwd=ROOT,check=True)
 run=subprocess.run(['vvp',str(exe)],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if run.returncode or 'PASS broker/tagged mailbox' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 evidence={'state':'passed','result':run.stdout.strip(),'sourceSHA256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sources},'qualification':'Actual broker and cdc_mailbox tagged request/receipt composition with modeled bridge acceptance/completion/drain. Not core_bridge_cmd or payload/status/MMIO integration, physical CDC constraints, independent-reset recovery or device qualification.'}
 p=ROOT/'research/companion/catalog-reader/command-mailbox-results.json';p.write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
