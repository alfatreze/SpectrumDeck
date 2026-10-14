#!/usr/bin/env python3
"""Finite cold-start/lock policy tests; not PLL silicon or power-up proof."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--short-hold-negative',action='store_true');args=p.parse_args()
 name='companion-startup-negative' if args.short_hold_negative else 'companion-startup-test'
 out=ROOT/'build'/name;out.mkdir(parents=True,exist_ok=True)
 source=ROOT/'src/fpga/diagnostic/companion_diagnostic_startup.sv'
 text=source.read_text()
 if args.short_hold_negative:
  assert text.count('if(&cold_count)')==1
  text=text.replace('if(&cold_count)','if(&cold_count[3:0])')
 (out/'startup-at-run.sv').write_text(text)
 fixture=ROOT/'tests/tb_companion_diagnostic_startup.sv';(out/'fixture-at-run.sv').write_bytes(fixture.read_bytes())
 cmd=['iverilog','-g2012','-s','tb_companion_diagnostic_startup','-o',str(out/'test.vvp'),str(out/'startup-at-run.sv'),str(out/'fixture-at-run.sv')]
 r=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr);assert not r.returncode,r.stderr
 r=subprocess.run(['vvp','-n',str(out/'test.vvp')],capture_output=True,text=True,timeout=10);(out/'run.log').write_text(r.stdout+r.stderr)
 if args.short_hold_negative:assert r.returncode and 'cold hold too short' in r.stdout,r.stdout
 else:assert not r.returncode and 'PASS startup' in r.stdout,r.stdout
 result={'state':'expected-counterexample' if args.short_hold_negative else 'passed','result':r.stdout,
 'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [source,fixture,Path(__file__)]},
 'generatedSHA256':{f.name:sha(f) for f in out.iterdir() if f.suffix in ['.sv','.log']},
 'limits':'Finite initialized binary controller with ideal bridge clock and modeled locks. No FPGA staggered power-up, actual clock frequency, vendor PLL/reset output behavior, metastability, physical timing or Pocket validation.'}
 (ROOT/'research/companion/diagnostic-target'/(name+'-results.json')).write_text(json.dumps(result,indent=2)+'\n');print(r.stdout)
if __name__=='__main__':main()
