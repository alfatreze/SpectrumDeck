#!/usr/bin/env python3
"""Isolated command ownership broker and stale-receipt counterexample."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--stale-receipt-negative',action='store_true');args=parser.parse_args()
 out=ROOT/('build/companion-command-broker-stale-negative' if args.stale_receipt_negative else 'build/companion-command-broker-test');out.mkdir(parents=True,exist_ok=True)
 
 sources=['src/fpga/core/companion_command_broker.sv','tests/tb_companion_command_broker.sv','tools/test_companion_command_broker.py']
 generated=out/'broker-at-run.sv';text=(ROOT/sources[0]).read_text()
 if args.stale_receipt_negative:
  anchor='PREPARE:if(!command_received)state<=SEND;';assert text.count(anchor)==1
  text=text.replace(anchor,'PREPARE:state<=SEND;')
 generated.write_text(text)
 exe=out/'test.vvp';subprocess.run(['iverilog','-g2012','-s','tb_companion_command_broker','-o',str(exe),str(generated),sources[1]],cwd=ROOT,check=True)
 run=subprocess.run(['vvp',str(exe)],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.stale_receipt_negative:
  if not run.returncode or 'old receipt accepted' not in run.stdout:raise SystemExit('Expected stale receipt counterexample missing: '+run.stdout+run.stderr)
 elif run.returncode or 'PASS broker' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 evidence={'state':'expected-counterexample' if args.stale_receipt_negative else 'passed','result':run.stdout.strip(),'generatedSourceSHA256':hashlib.sha256(generated.read_bytes()).hexdigest(),'sourceSHA256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sources},'qualification':'Supervisor-domain broker preparation with modeled receipt/done/drained inputs. Ticket saturation uses seeded counter boundary. Not actual APF/mailbox/payload composition, exported command acceptance, physical timing or device qualification.'}
 if args.stale_receipt_negative and (out/'initial-timeout.log').exists():
  evidence['priorFixtureFailure']={'reason':'First negative fixture sampled only after three clocks and missed a short acceptance pulse; timeout retained. Corrected observer checks every receiving edge.', 'SHA256':{n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in ['initial-timeout.log','timeout-fixture-at-run.sv']}}
 p=ROOT/('research/companion/catalog-reader/command-broker-negative-results.json' if args.stale_receipt_negative else 'research/companion/catalog-reader/command-broker-results.json');p.write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
