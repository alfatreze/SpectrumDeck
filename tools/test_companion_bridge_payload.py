#!/usr/bin/env python3
"""Actual template BRAM with new isolated payload ownership controller."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--stale-epoch-negative',action='store_true');args=parser.parse_args()
 out=ROOT/('build/companion-bridge-payload-stale-negative' if args.stale_epoch_negative else 'build/companion-bridge-payload-test');out.mkdir(parents=True,exist_ok=True)
 common=(ROOT/'src/fpga/apf/common.v').read_text();a=common.index('module bram_block_dp #(');b=common.index('endmodule',a)+len('endmodule')
 ram=out/'actual-bram.v';c=common.index('module synch_3 #');e=common.index('endmodule',c)+len('endmodule');ram.write_text(common[a:b]+'\n'+common[c:e]+'\n')
 sources=['src/fpga/core/companion_payload_buffer.sv','src/fpga/apf/common.v','tests/tb_companion_bridge_payload.sv','tools/test_companion_bridge_payload.py','src/fpga/core/core_bridge_cmd.v','src/fpga/core/reset_release.sv','src/fpga/core/cdc_mailbox.sv','src/fpga/core/bridge_mailboxes.sv']
 fixture=out/'fixture-at-run.sv';text=(ROOT/sources[2]).read_text()
 if args.stale_epoch_negative:
  text=text.replace('    reg release_payload=0;', '    reg early_start=0;reg release_payload=0;')
  text=text.replace('.start(dut.command_valid && captured_flags[4])','.start(early_start)')
  text=text.replace('.requested_bytes(captured_length[8:0])','.requested_bytes(length[8:0])')
  text=text.replace('            command_send(0);wait(payload_owned);','            @(negedge clk);early_start=1;@(negedge clk);early_start=0;repeat(3)@(negedge clk);\n            command_send(0);wait(payload_owned);')
 fixture.write_text(text)
 exe=out/'test.vvp';subprocess.run(['iverilog','-g2012','-s','tb_companion_bridge_payload','-o',str(exe),sources[0],str(ram),str(fixture),*sources[4:]],cwd=ROOT,check=True)
 run=subprocess.run(['vvp',str(exe)],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.stale_epoch_negative:
  if not run.returncode or 'stale command completion captured' not in run.stdout:raise SystemExit('Negative probe did not produce expected stale completion: '+run.stdout+run.stderr)
 elif run.returncode or 'PASS actual bridge' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 evidence={'state':'expected-counterexample' if args.stale_epoch_negative else 'passed','result':run.stdout.strip(),'sourceSHA256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sources},'extractedCommonSHA256':hashlib.sha256(ram.read_bytes()).hexdigest(),'generatedFixtureSHA256':hashlib.sha256(fixture.read_bytes()).hexdigest(),'qualification':'Actual command FSM and mailboxes with payload RAM, test-only hierarchy observation/local drain and emulated host. No production arbitration/status crossing/MMIO/host-idle binding, resource packing, timing or Pocket qualification. Datatable unused/stubbed; no real header/filesystem/device test. Test base0x60000000 is synthetic, not an allocated production companion window.'}
 p=ROOT/('research/companion/catalog-reader/bridge-payload-negative-results.json' if args.stale_epoch_negative else 'research/companion/catalog-reader/bridge-payload-results.json');p.write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
