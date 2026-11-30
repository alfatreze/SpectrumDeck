#!/usr/bin/env python3
"""Native bank/reservation guards, with undrained-release counterexample."""
import hashlib,json,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/companion-native-bus-guards-test';out.mkdir(parents=True,exist_ok=True)
 src=ROOT/'src/fpga/core/companion_native_ioctl_bus.sv';fixture=ROOT/'tests/tb_companion_native_bus_guards.sv'
 shutil.copy2(fixture,out/'fixture-at-run.sv');shutil.copy2(Path(__file__),out/'runner-at-run.py');text=src.read_text();results={}
 anchor='wire release_ready=reserved && loader_idle && !transport_busy;';assert text.count(anchor)==1
 for name in ['positive','undrained-release-negative']:
  work=out/name;work.mkdir(exist_ok=True);generated=work/'bus-at-run.sv';generated.write_text(text if name=='positive' else text.replace(anchor,'wire release_ready=reserved && loader_idle;'))
  c=subprocess.run(['iverilog','-g2012','-s','tb_companion_native_bus_guards','-o',str(work/'test.vvp'),str(out/'fixture-at-run.sv'),str(generated)],capture_output=True,text=True)
  (work/'compile.log').write_text(c.stdout+c.stderr);c.check_returncode()
  r=subprocess.run(['vvp',str(work/'test.vvp')],capture_output=True,text=True,timeout=30);(work/'run.log').write_text(r.stdout+r.stderr)
  if name=='positive':assert r.returncode==0 and 'PASS native reservation bus' in r.stdout,r.stdout+r.stderr
  else:assert r.returncode!=0 and 'response owner=1 address=00 error=0' in r.stdout,r.stdout+r.stderr
  results[name]={'exitCode':r.returncode,'output':r.stdout}
 report={'state':'passed-with-expected-negative','results':results,'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in [src,fixture,Path(__file__)]},'generatedSHA256':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()},'limits':'Finite supervisor-domain register guard fixture; parent supplies authoritative idle/lifetime/transport predicates. Linked actual Pico/APF lifetime is separate evidence. No physical/reset/late-write qualification.'}
 (ROOT/'research/companion/diagnostic-target/native-bus-guards-results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(results,indent=2))
if __name__=='__main__':main()
