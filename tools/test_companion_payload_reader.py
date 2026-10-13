#!/usr/bin/env python3
"""Guarded supervisor reads through actual template registered BRAM."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--range-negative',action='store_true');args=p.parse_args()
 out=ROOT/('build/companion-payload-reader-negative' if args.range_negative else 'build/companion-payload-reader-test');out.mkdir(parents=True,exist_ok=True)
 sources=['src/fpga/core/companion_payload_reader.sv','src/fpga/apf/common.v','tests/tb_companion_payload_reader.sv','tools/test_companion_payload_reader.py']
 common=(ROOT/sources[1]).read_text();a=common.index('module bram_block_dp #(');b=common.index('endmodule',a)+len('endmodule')
 ram=out/'actual-bram.v';ram.write_text(common[a:b]+'\n')
 reader=out/'reader-at-run.sv';text=(ROOT/sources[0]).read_text()
 if args.range_negative:text=text.replace(' && offset<count','').replace(' && request_offset<result_bytes','')
 reader.write_text(text);fixture=out/'fixture-at-run.sv';fixture.write_text((ROOT/sources[2]).read_text())
 compiled=subprocess.run(['iverilog','-g2012','-s','tb_companion_payload_reader','-o',str(out/'test.vvp'),str(reader),str(ram),str(fixture)],cwd=ROOT,capture_output=True,text=True)
 (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
 if compiled.returncode:raise SystemExit(compiled.stdout+compiled.stderr)
 run=subprocess.run(['vvp',str(out/'test.vvp')],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.range_negative:
  if not run.returncode or 'guarded byte mismatch' not in run.stdout:raise SystemExit('Range negative missed: '+run.stdout+run.stderr)
 elif run.returncode or 'PASS guarded payload reader:32896 bytes/520 rejected' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 evidence={'state':'expected-counterexample' if args.range_negative else 'passed','result':run.stdout.strip(),
  'sourceSHA256':{n:sha(ROOT/n) for n in sources},'generatedSHA256':{p.name:sha(p) for p in (reader,ram,fixture)},
  'qualification':'Actual template registered BRAM with modeled coherent supervisor result. All initialized bytes for each1..256 length; cold/out-of-length bytes never authorized. Ticket/error/result-take/release/length checks, held request dedup and pending/held revocation. Not actual APF composed CPU binding/MMIO/Pico firmware/physical CDC/timing/device qualification.'}
 (ROOT/('research/companion/catalog-reader/payload-reader-negative-results.json' if args.range_negative else 'research/companion/catalog-reader/payload-reader-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
