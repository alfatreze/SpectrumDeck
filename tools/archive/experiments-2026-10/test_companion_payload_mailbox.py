#!/usr/bin/env python3
"""Actual template BRAM with new isolated payload ownership controller."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'build/companion-payload-mailbox-test';out.mkdir(parents=True,exist_ok=True)
 
 sources=['src/fpga/core/companion_payload_mailbox.sv','src/fpga/core/cdc_mailbox.sv','tests/tb_companion_payload_mailbox.sv','tools/test_companion_payload_mailbox.py']
 exe=out/'test.vvp';subprocess.run(['iverilog','-g2012','-s','tb_companion_payload_mailbox','-o',str(exe),sources[0],sources[1],sources[2]],cwd=ROOT,check=True)
 run=subprocess.run(['vvp',str(exe)],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if run.returncode or 'PASS payload mailboxes' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 evidence={'state':'passed','result':run.stdout.strip(),'sourceSHA256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sources},'qualification':'Actual cdc_mailbox result/release preparation component; ideal asynchronous clocks and explicit ownership/tickets. No integrated real broker, MMIO, arbitration, independent reset, physical CDC path constraints or device qualification.'}
 p=ROOT/'research/companion/catalog-reader/payload-mailbox-results.json';p.write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
