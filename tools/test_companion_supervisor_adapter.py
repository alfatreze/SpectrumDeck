#!/usr/bin/env python3
"""Signal-level supervisor frontend and configured coherent timebase."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--drain-negative',action='store_true');args=parser.parse_args()
 out=ROOT/('build/companion-supervisor-adapter-negative' if args.drain_negative else 'build/companion-supervisor-adapter-test');out.mkdir(parents=True,exist_ok=True)
 sources=['src/fpga/core/companion_supervisor_adapter.sv','src/fpga/core/companion_millisecond_clock.sv',
  'src/fpga/core/companion_payload_reader.sv','tests/tb_companion_supervisor_adapter.sv','tools/test_companion_supervisor_adapter.py']
 fixture=out/'fixture-at-run.sv';fixture.write_text((ROOT/sources[3]).read_text())
 adapter=out/'adapter-at-run.sv';text=(ROOT/sources[0]).read_text()
 if args.drain_negative:text=text.replace('!transport_busy && !result_valid && !pending','!result_valid && !pending',1)
 adapter.write_text(text)
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_supervisor_adapter','-o',str(out/'test.vvp'),str(adapter),*sources[1:3],str(fixture)],cwd=ROOT,capture_output=True,text=True)
 (out/'compile.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise SystemExit(run.stdout+run.stderr)
 run=subprocess.run(['vvp',str(out/'test.vvp')],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.drain_negative:
  if not run.returncode or 'busy drained early' not in run.stdout:raise SystemExit('Drain negative missed: '+run.stdout+run.stderr)
 elif run.returncode or 'PASS supervisor adapter' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 evidence={'state':'expected-counterexample' if args.drain_negative else 'passed','result':run.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},'fixtureSHA256':sha(fixture),'generatedAdapterSHA256':sha(adapter),
  'qualification':'Signal-level supervisor adapter with modeled broker grant/acceptance/result/drain and registered RAM return. Configured7MHz cycle divisor7000 tested with ideal10ns simulation clock, not7MHz real-time/device claim. Rollover seeded internally, default disabled. No production MMIO/slot allocation, actual APF adapter composition, Pico/Ccallbacks/linked firmware, physical clock/CDC/timing or device qualification.'}
 (ROOT/('research/companion/catalog-reader/supervisor-adapter-negative-results.json' if args.drain_negative else 'research/companion/catalog-reader/supervisor-adapter-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
