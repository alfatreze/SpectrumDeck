#!/usr/bin/env python3
import argparse,hashlib,json,subprocess
from pathlib import Path
from prepare_companion_metadata_bridge import metadata_bridge
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--epoch-negative',action='store_true');args=p.parse_args()
 out=ROOT/'build'/('companion-metadata-negative' if args.epoch_negative else 'companion-metadata-test');out.mkdir(parents=True,exist_ok=True)
 bridge=out/'bridge-at-run.v';bridge.write_text(metadata_bridge((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text()))
 candidate=out/'metadata-at-run.sv';text=(ROOT/'src/fpga/diagnostic/companion_catalog_metadata.sv').read_text()
 if args.epoch_negative:
  anchor='slot_update && update_id==catalog_slot';assert text.count(anchor)==1
  text=text.replace(anchor,anchor+' && size_bytes!={16\'b0,update_size}')
 candidate.write_text(text)
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/'tests/tb_companion_metadata.sv').read_bytes())
 names=['src/fpga/core/core_bridge_cmd.v','src/fpga/core/reset_release.sv','src/fpga/core/bridge_mailboxes.sv','src/fpga/core/cdc_mailbox.sv','src/fpga/apf/common.v','src/fpga/apf/mf_datatable.v','src/fpga/diagnostic/companion_catalog_metadata.sv','src/fpga/diagnostic/companion_catalog_metadata_link.sv','tools/prepare_companion_bridge.py','tools/prepare_companion_lifetime_bridge.py','tools/prepare_companion_metadata_bridge.py','tools/test_companion_metadata.py','tests/tb_companion_metadata.sv','src/fpga/diagnostic/companion_diagnostic_catalog_metadata.sv','src/fpga/diagnostic/companion_catalog_metadata_bus.sv']
 cmd=['iverilog','-g2012','-s','tb_companion_metadata','-o',str(out/'test.vvp'),str(fixture),str(bridge),str(candidate),*names[1:5],names[7],*names[-2:]]
 run=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=20);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.epoch_negative:assert run.returncode and 'identical reload epoch lost' in run.stdout,run.stdout
 else:assert not run.returncode and 'PASS actual APF metadata' in run.stdout,run.stdout+run.stderr
 record={'state':'expected-counterexample' if args.epoch_negative else 'passed','result':run.stdout,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in (bridge,candidate,fixture,out/'compile.log',out/'run.log')},'limits':'Actual derived APF command FSM; modeled host writes and source-derived datatable latency. Unequal ideal clocks, configured constant synthetic slot345, joint reset, no vendor RAM/physical CDC/Pico firmware/fulltop/card qualification. Latest metadata snapshots coalesce; epoch is modulo32, not durable identity.'}
 (ROOT/'research/companion/diagnostic-target'/('metadata-negative-results.json' if args.epoch_negative else 'metadata-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()
