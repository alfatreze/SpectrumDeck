#!/usr/bin/env python3
"""Declaration-adapted original APF SPI FSM plus diagnostic logical read mux."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from prepare_companion_lifetime_bridge import lifetime_bridge
from prepare_apf_spi_sim import adapt
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--current-address-negative',action='store_true');args=parser.parse_args()
 out=ROOT/'build'/('companion-bridge-spi-negative' if args.current_address_negative else 'companion-bridge-spi-test');out.mkdir(parents=True,exist_ok=True)
 derived=out/'companion_lifetime_bridge_cmd.v';derived.write_text(lifetime_bridge((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text()))
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/'tests/tb_companion_bridge_spi.sv').read_bytes())
 spi=out/'io_bridge_peripheral-sim.v';spi.write_text(adapt((ROOT/'src/fpga/apf/io_bridge_peripheral.v').read_text()))
 mux=out/'mux-at-run.sv';text=(ROOT/'src/fpga/core/companion_diagnostic_bridge_mux.sv').read_text()
 if args.current_address_negative:
  anchor="selected?apf_data:32'b0";assert text.count(anchor)==1;text=text.replace(anchor,"known_read(address)?apf_data:32'b0")
 mux.write_text(text)
 names=['src/fpga/core/companion_diagnostic_bridge_mux.sv','src/fpga/core/core_bridge_cmd.v','src/fpga/core/reset_release.sv','src/fpga/core/bridge_mailboxes.sv','src/fpga/core/cdc_mailbox.sv','src/fpga/apf/common.v','src/fpga/core/companion_diagnostic_lifecycle.sv','src/fpga/apf/io_bridge_peripheral.v','tests/tb_companion_bridge_spi.sv','tools/test_companion_bridge_spi.py','tools/prepare_companion_lifetime_bridge.py','tools/prepare_companion_bridge.py','tools/prepare_apf_spi_sim.py']
 run=subprocess.run(['iverilog','-g2012',*(['-DCURRENT_ADDRESS_NEGATIVE'] if args.current_address_negative else []),'-s','tb_companion_bridge_spi','-o',str(out/'test.vvp'),str(fixture),str(derived),str(mux),*names[2:7],str(spi)],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=30);(out/'run.log').write_text(run.stdout+run.stderr);
 if args.current_address_negative:assert run.returncode and 'SPI buffered prior word' in run.stdout,run.stdout+run.stderr
 else:assert not run.returncode and 'PASS actual APF SPI' in run.stdout,run.stdout+run.stderr
 record={'state':'expected-counterexample' if args.current_address_negative else 'passed','result':run.stdout,'negativeMeaning':'Current-address selection returns the wrong previously buffered word after priming. Negative observer ignores only the discarded first response unknown, then requires known pin data and the initialized prior-word failure. Not electrical timing evidence.' if args.current_address_negative else None,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.sv','.log']},'preservedFailureSHA256':{p.name:sha(p) for p in out.glob('initial-*')},'qualification':'Declaration-adapted io_bridge_peripheral original FSM serial physical-port edges/tri-state turnaround, actual diagnostic APF FSM/lifecycle/read mux, nativeMSB/endian0/buffered prior read, modeled host SPI driver/datatable. Exact reverse declaration/driver transform verified; production source untouched. No injected internal SPI state/read registers; not unmodified Icarus/vendor compile. Not board electrical timing/metastability/allSPI rates/vendor datatable/PAD/CPU/fulltop/Pocket proof.'}
 (ROOT/'research/companion/diagnostic-target'/('bridge-spi-negative-results.json' if args.current_address_negative else 'bridge-spi-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()
