#!/usr/bin/env python3
"""Bus-forced structural extraction guards; separate from native CPU execution."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--alias-negative',action='store_true');parser.add_argument('--revision-v2',action='store_true');args=parser.parse_args()
 out=ROOT/'build'/('companion-supervisor-decode-v2-negative' if args.alias_negative else 'companion-supervisor-decode-v2-test') if args.revision_v2 else ROOT/'build'/('companion-supervisor-decode-negative' if args.alias_negative else 'companion-supervisor-decode-test');out.mkdir(parents=True,exist_ok=True)
 base=ROOT/'build/companion-c-catalog-loop-chain-test';old=json.loads((ROOT/'research/companion/diagnostic-target/c-catalog-loop-chain-results.json').read_text())
 for name in ['probe.hex','font.hex']:
  assert sha(base/name)==old['generatedSHA256'][name];(out/name).write_bytes((base/name).read_bytes())
 text=(ROOT/'src/fpga/core/companion_diagnostic_supervisor.sv').read_text()
 if args.alias_negative:
  anchor="cpu_address[31:14]==18'h04000";assert text.count(anchor)==1;text=text.replace(anchor,"cpu_address[31:28]==1")
 generated=out/'supervisor-at-run.sv';generated.write_text(text)
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/'tests/tb_companion_supervisor_decode.sv').read_bytes())
 rtl=[n for n in old['sourceSHA256'] if n.startswith('src/fpga/core/') and n!='src/fpga/core/core_bridge_cmd.v']
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_supervisor_decode','-o',str(out/'test.vvp'),str(fixture),str(generated),*rtl],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise SystemExit(run.stdout+run.stderr)
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=20);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.alias_negative:assert run.returncode and 'RAM alias escaped' in run.stdout,run.stdout+run.stderr
 else:assert not run.returncode and 'PASS exact16KiB' in run.stdout,run.stdout+run.stderr
 names=rtl+['src/fpga/core/companion_diagnostic_supervisor.sv','tests/tb_companion_supervisor_decode.sv','tools/test_companion_supervisor_decode.py']
 evidence={'state':'expected-counterexample' if args.alias_negative else 'passed','result':run.stdout+run.stderr,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.sv','.hex','.log']},'qualification':'Forced CPU bus wires test exact memory decode/configuration/byte-bank storage, not executed firmware, physical timing, arbitrary occupied reset or device proof.'}
 filename=('supervisor-decode-v2-negative-results.json' if args.alias_negative else 'supervisor-decode-v2-results.json') if args.revision_v2 else ('supervisor-decode-negative-results.json' if args.alias_negative else 'supervisor-decode-results.json')
 (ROOT/'research/companion/diagnostic-target'/filename).write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()
