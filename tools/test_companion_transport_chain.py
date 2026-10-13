#!/usr/bin/env python3
"""Actual bridge with broker/tagged command/payload/result/release composition."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/companion-transport-chain-test';out.mkdir(parents=True,exist_ok=True)
 common=(ROOT/'src/fpga/apf/common.v').read_text();pieces=[]
 for marker in ('module bram_block_dp #(','module synch_3 #'):
  a=common.index(marker);b=common.index('endmodule',a)+len('endmodule');pieces.append(common[a:b])
 ram=out/'actual-bram.v';ram.write_text('\n'.join(pieces)+'\n')
 sources=['src/fpga/core/companion_payload_buffer.sv','src/fpga/apf/common.v',
 'tests/tb_companion_transport_chain.sv','tools/test_companion_transport_chain.py',
 'src/fpga/core/core_bridge_cmd.v','src/fpga/core/reset_release.sv','src/fpga/core/cdc_mailbox.sv',
 'src/fpga/core/bridge_mailboxes.sv','src/fpga/core/companion_command_broker.sv',
 'src/fpga/core/companion_command_mailbox.sv','src/fpga/core/companion_payload_mailbox.sv']
 fixture=out/'fixture-at-run.sv';fixture.write_text((ROOT/sources[2]).read_text())
 cmd=['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),sources[0],str(ram),str(fixture),*sources[4:]]
 old=out/'declaration-failure-fixture.sv'
 if old.exists() and not (out/'initial-elaboration-error.log').exists():
  prior=cmd.copy();prior[prior.index(str(fixture))]=str(old)
  failed=subprocess.run(prior,cwd=ROOT,capture_output=True,text=True)
  assert failed.returncode and 'declared here' in failed.stderr
  (out/'initial-elaboration-error.log').write_text(failed.stdout+failed.stderr)
 subprocess.run(cmd,cwd=ROOT,check=True)
 run=subprocess.run(['vvp',str(out/'test.vvp')],cwd=ROOT,capture_output=True,text=True,timeout=60)
 (out/'run.log').write_text(run.stdout+run.stderr)
 if run.returncode or 'PASS actual transport chain' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 evidence={'state':'passed','result':run.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},
 'extractedCommonSHA256':sha(ram),'generatedFixtureSHA256':sha(fixture),
 'qualification':'Actual broker/tagged request/receipt/APF FSM/payload/status/release/drain test composition with internal acceptance/idle observations and emulated host. Legacy offers modeled, not full IOCTL/disk/ROM service. Unused datatable stubbed. No production exported acceptance/drain, guarded CPU MMIO/C binding/firmware, arbitrary host late-write/reset, physical CDC/timing or Pocket qualification; synthetic slot/base.',
 'priorFixtureFailure':{'reason':'Initial fixture forward declarations were implicitly bound incorrectly by Icarus; corrected declaration ordering only. Original fixture and error reproduced/preserved.', 'SHA256':{n:sha(out/n) for n in ['declaration-failure-fixture.sv','initial-elaboration-error.log']} if old.exists() else {}}}
 (ROOT/'research/companion/catalog-reader/transport-chain-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
