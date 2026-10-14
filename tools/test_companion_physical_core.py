#!/usr/bin/env python3
import argparse,hashlib,json,subprocess,shutil
from pathlib import Path
from prepare_companion_top_bridge import top_bridge
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--receipt-negative',action='store_true');args=p.parse_args()
 out=ROOT/'build'/('companion-physical-startup-negative' if args.receipt_negative else 'companion-physical-startup-test');out.mkdir(parents=True,exist_ok=True)
 (out/'spin.hex').write_text('0000006f\n'*4096);shutil.copyfile(ROOT/'build/companion-metadata-cpu-loop-test/font.hex',out/'font.hex')
 old=json.loads((ROOT/'research/companion/diagnostic-target/supervisor-source-manifest-v2.json').read_text())
 names=list(dict.fromkeys(n for group in old['groups'].values() for n in group))
 names += [str(p.relative_to(ROOT)) for p in (ROOT/'src/fpga/diagnostic').glob('*.sv')]+['src/fpga/diagnostic/companion_diagnostic_core_body.svh','src/fpga/core/companion_diagnostic_bridge_mux.sv','src/fpga/core/bridge_mailboxes.sv','tools/prepare_companion_top_bridge.py','tools/prepare_companion_metadata_bridge.py','tools/prepare_companion_lifetime_bridge.py','tools/prepare_companion_bridge.py','tools/test_companion_physical_core.py','tests/tb_companion_physical_core.sv']
 names=list(dict.fromkeys(names));rtl=[n for n in names if n.startswith('src/fpga/core/') and n.endswith(('.sv','.v')) and n!='src/fpga/core/core_bridge_cmd.v']
 rtl += [n for n in names if n.startswith('src/fpga/diagnostic/') and n.endswith('.sv') and n!='src/fpga/diagnostic/companion_diagnostic_clocks.sv']
 common='src/fpga/apf/common.v'
 if common not in rtl:rtl.append(common)
 bridge=out/'bridge-at-run.v';bridge.write_text(top_bridge((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text()))
 body=(ROOT/'src/fpga/diagnostic/companion_diagnostic_core_body.svh').read_text()
 if args.receipt_negative:
  anchor='else if(accepted_bridge)begin receipt_valid<=0;receipt_ticket<=bridge_ticket;end'
  assert body.count(anchor)==1;body=body.replace(anchor,'else if(accepted_bridge)begin receipt_ticket<=bridge_ticket;end')
 (out/'companion_diagnostic_core_body.svh').write_text(body)
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/'tests/tb_companion_physical_core.sv').read_bytes())
 run=subprocess.run(['iverilog','-g2012','-I',str(out),'-s','tb_companion_physical_core','-o',str(out/'test.vvp'),str(fixture),str(bridge),*rtl],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=30);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.receipt_negative:assert run.returncode and 'stale receipt reused' in run.stdout,run.stdout
 else:assert not run.returncode and 'PASS diagnostic core boundary' in run.stdout,run.stdout
 record={'state':'expected-counterexample' if args.receipt_negative else 'passed','result':run.stdout,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.sv','.svh','.v','.log','.hex']},'limits':'APF-compatible diagnostic core body with actual APF command/transport/supervisor/metadata/safe pins. CPU bus outputs forced by serialized tasks; not Pico executing firmware. PLL interface replaced by explicit ideal clock model; vendor table latency modeled. No actual APF physical wrapper/PAD PHY/QSF/SDC/map/fit/electrical/Pocket/PLL or arbitrary late-write/occupied-lockloss qualification. Result receipt proves ordered APF terminal response, not host no-latewrite behavior.'}
 (ROOT/'research/companion/diagnostic-target'/('physical-startup-negative-results.json' if args.receipt_negative else 'physical-startup-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()
