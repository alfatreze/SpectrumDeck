#!/usr/bin/env python3
import argparse,json,hashlib,subprocess
from pathlib import Path
from prepare_companion_lifetime_bridge import lifetime_bridge
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--current-address-negative',action='store_true');args=p.parse_args()
 out=ROOT/'build'/('companion-bridge-mux-negative' if args.current_address_negative else 'companion-bridge-mux-test');out.mkdir(parents=True,exist_ok=True)
 text=(ROOT/'src/fpga/core/companion_diagnostic_bridge_mux.sv').read_text()
 if args.current_address_negative:
  anchor='selected?apf_data:32\'b0';assert text.count(anchor)==1;text=text.replace(anchor,'known_read(address)?apf_data:32\'b0')
 mux=out/'mux-at-run.sv';mux.write_text(text)
 derived=out/'companion_lifetime_bridge_cmd.v';derived.write_text(lifetime_bridge((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text()))
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/'tests/tb_companion_bridge_mux.sv').read_bytes())
 names=['src/fpga/core/companion_diagnostic_bridge_mux.sv','src/fpga/core/core_bridge_cmd.v','src/fpga/core/reset_release.sv','src/fpga/core/bridge_mailboxes.sv','src/fpga/core/cdc_mailbox.sv','src/fpga/apf/common.v','src/fpga/core/companion_diagnostic_lifecycle.sv','tests/tb_companion_bridge_mux.sv','tools/test_companion_bridge_mux.py','tools/prepare_companion_lifetime_bridge.py','tools/prepare_companion_bridge.py']
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_bridge_mux','-o',str(out/'test.vvp'),str(fixture),str(mux),str(derived),*names[2:7]],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=20);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.current_address_negative:assert run.returncode and 'held response source changed' in run.stdout,run.stdout
 else:assert not run.returncode and 'PASS logical host bridge' in run.stdout,run.stdout
 record={'state':'expected-counterexample' if args.current_address_negative else 'passed','result':run.stdout,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.sv','.log']},'qualification':'Logical host bridge strobes through actual diagnostic APF command FSM/mailboxes/lifecycle/read register/endian0, registered-response selector, modeled vendor datatable latency/data. Not real SPI PAD/fulltop/vendorRAM/host filesystem/Pico/physical timing/Pocket proof. Fixed read48 params live in APF registers; filename/open structures excluded.'}
 (ROOT/'research/companion/diagnostic-target'/('bridge-mux-negative-results.json' if args.current_address_negative else 'bridge-mux-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()
