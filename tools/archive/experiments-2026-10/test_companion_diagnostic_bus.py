#!/usr/bin/env python3
"""Diagnostic relative-register request protocol; no production address decode."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--held-negative',action='store_true');args=parser.parse_args()
 out=ROOT/('build/companion-diagnostic-bus-negative' if args.held_negative else 'build/companion-diagnostic-bus-test');out.mkdir(parents=True,exist_ok=True)
 sources=['src/fpga/core/companion_diagnostic_bus.sv','tests/tb_companion_diagnostic_bus.sv','tools/test_companion_diagnostic_bus.py','src/companion/diagnostic_transport_registers.h']
 fixture=out/'fixture-at-run.sv';fixture.write_text((ROOT/sources[1]).read_text())
 generated=out/'bus-at-run.sv';text=(ROOT/sources[0]).read_text()
 if args.held_negative:text=text.replace('request && !held && !copy_wait','request && !copy_wait',1)
 generated.write_text(text)
 r=subprocess.run(['iverilog','-g2012','-s','tb_companion_diagnostic_bus','-o',str(out/'test.vvp'),str(generated),str(fixture)],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr)
 if r.returncode:raise SystemExit(r.stdout+r.stderr)
 r=subprocess.run(['vvp',str(out/'test.vvp')],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(r.stdout+r.stderr)
 if args.held_negative:
  if not r.returncode or 'submit capture/dedup' not in r.stdout:raise SystemExit('Held negative missed: '+r.stdout+r.stderr)
 elif r.returncode or 'PASS diagnostic bus' not in r.stdout:raise SystemExit(r.stdout+r.stderr)
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 evidence={'state':'expected-counterexample' if args.held_negative else 'passed','result':r.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},'fixtureSHA256':sha(fixture),'generatedBusSHA256':sha(generated),
  'qualification':'Relative diagnostic bus ABI with externally supplied selection, held valid/ready and modeled frontend/copy/time. No absolute production address allocation, actual Pico/APF bus composition/C callbacks/firmware/physical timing/device qualification. CPU must deassert valid after ready; no dropped pending request/reset recovery claim.'}
 (ROOT/('research/companion/catalog-reader/diagnostic-bus-negative-results.json' if args.held_negative else 'research/companion/catalog-reader/diagnostic-bus-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print(r.stdout.strip())
if __name__=='__main__':main()
