#!/usr/bin/env python3
"""Actual bridge with broker/tagged command/payload/result/release composition."""
import argparse,hashlib,json,subprocess
from prepare_companion_bridge import derive
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--exported-interface',action='store_true');args=parser.parse_args()
 out=ROOT/('build/companion-transport-export-test' if args.exported_interface else 'build/companion-transport-chain-test');out.mkdir(parents=True,exist_ok=True)
 common=(ROOT/'src/fpga/apf/common.v').read_text();pieces=[]
 for marker in ('module bram_block_dp #(','module synch_3 #'):
  a=common.index(marker);b=common.index('endmodule',a)+len('endmodule');pieces.append(common[a:b])
 ram=out/'actual-bram.v';ram.write_text('\n'.join(pieces)+'\n')
 sources=['src/fpga/core/companion_payload_buffer.sv','src/fpga/apf/common.v',
 'tests/tb_companion_transport_chain.sv','tools/test_companion_transport_chain.py',
 'src/fpga/core/core_bridge_cmd.v','src/fpga/core/reset_release.sv','src/fpga/core/cdc_mailbox.sv',
 'src/fpga/core/bridge_mailboxes.sv','src/fpga/core/companion_command_broker.sv',
 'src/fpga/core/companion_command_mailbox.sv','src/fpga/core/companion_payload_mailbox.sv']
 fixture=out/'fixture-at-run.sv';text=(ROOT/sources[2]).read_text()
 bridge_source=sources[4]
 if args.exported_interface:
  original=(ROOT/bridge_source).read_text();generated=out/'companion_core_bridge_cmd.v';generated.write_text(derive(original))
  # Export-only derivation must round trip to the entire original normalized body.
  from prepare_companion_bridge import PORTS,ASSIGNS
  assert generated.read_text().replace('module companion_core_bridge_cmd (\n'+PORTS,'module core_bridge_cmd (',1).replace(ASSIGNS+'\nendmodule','endmodule',1)==original
  try:derive(original.replace('wire [197:0] bridge_command;','wire [196:0] bridge_command;'))
  except ValueError:pass
  else:raise AssertionError('source drift guard did not reject')
  bridge_source=str(generated)
  text=text.replace('    core_bridge_cmd dut(','''    wire actual_accept,actual_reset,target_idle;wire [197:0] actual_command;
    companion_core_bridge_cmd dut(.diagnostic_command_accepted(actual_accept),
        .diagnostic_command(actual_command),.diagnostic_bridge_reset_n(actual_reset),
        .diagnostic_target_idle(target_idle),''')
  text=text.replace('dut.bridge_reset_n','actual_reset').replace('dut.command_valid','actual_accept')
  text=text.replace('dut.tstate==0 && raw_done && !dut.target_dataslot_read_48_queue && !actual_accept','target_idle && raw_done')
  text=text.replace('    task host_write', '''    always @(posedge clk) begin
      if(actual_accept !== dut.command_valid || actual_command !== dut.bridge_command || actual_reset !== dut.bridge_reset_n)
        $fatal(1,"export differs from original bridge node");
      if(actual_accept && actual_command !== {bid,boffset,bhi,bbase,blength,bflags,32'h70000000,response_pointer})
        $fatal(1,"exported accepted descriptor differs");
    end
    task host_write''')
  sources.append('tools/prepare_companion_bridge.py')
 fixture.write_text(text)
 cmd=['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),sources[0],str(ram),str(fixture),bridge_source,*sources[5:11]]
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
 'diagnosticExport':{'enabled':args.exported_interface,'exportOnlyRoundTrip':args.exported_interface,'sourceDriftRejected':args.exported_interface,'generatedSHA256':sha(generated) if args.exported_interface else None},
 'qualification':('Diagnostic copy exports actual acceptance/198-bit descriptor/reset and all-target-queue local idle; functional body round trips to original. Exported ports drive transport controls, hierarchy remains only in test assertions/APF parameter oracle. ' if args.exported_interface else '')+'Actual broker/tagged request/receipt/APF FSM/payload/status/release/drain test composition with internal acceptance/idle observations and emulated host. Legacy offers modeled, not full IOCTL/disk/ROM service. Unused datatable stubbed. No production exported acceptance/drain, guarded CPU MMIO/C binding/firmware, arbitrary host late-write/reset, physical CDC/timing or Pocket qualification; synthetic slot/base.',
 'priorFixtureFailure':{'reason':'Initial fixture forward declarations were implicitly bound incorrectly by Icarus; corrected declaration ordering only. Original fixture and error reproduced/preserved.', 'SHA256':{n:sha(out/n) for n in ['declaration-failure-fixture.sv','initial-elaboration-error.log']} if old.exists() else {}}}
 (ROOT/('research/companion/catalog-reader/transport-export-results.json' if args.exported_interface else 'research/companion/catalog-reader/transport-chain-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
