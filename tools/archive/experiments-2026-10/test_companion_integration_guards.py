#!/usr/bin/env python3
"""Bounded event saturation and guest register bus with hard-fault negative."""
import hashlib,json,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/companion-integration-guards-test';out.mkdir(exist_ok=True,parents=True)
 names=['companion_update_event_channel.sv','cdc_mailbox.sv','companion_guest_launch_bus.sv','companion_guest_launch_control.sv','reset_release.sv']
 sources=[ROOT/'src/fpga/core'/n for n in names];fixture=ROOT/'tests/tb_companion_integration_guards.sv'
 for p in sources+[fixture,Path(__file__)]:shutil.copy2(p,out/p.name)
 results={}
 for profile in ['positive','hard-fault-negative']:
  work=out/profile;work.mkdir(exist_ok=True)
  bus=work/'guest-bus.sv';text=sources[2].read_text();assert text.count('failed || hard_failure')==1
  bus.write_text(text if profile=='positive' else text.replace('failed || hard_failure','failed'))
  inputs=[out/p.name for p in sources if p!=sources[2]]+[bus,out/fixture.name]
  cmd=['iverilog','-g2012','-s','tb_companion_integration_guards','-o',str(work/'test.vvp'),*map(str,inputs)]
  c=subprocess.run(cmd,capture_output=True,text=True);(work/'compile.log').write_text(c.stdout+c.stderr);c.check_returncode()
  r=subprocess.run(['vvp',str(work/'test.vvp')],capture_output=True,text=True,timeout=30);(work/'run.log').write_text(r.stdout+r.stderr)
  if profile=='positive':assert r.returncode==0 and 'PASS bounded update saturation' in r.stdout,r.stdout+r.stderr
  else:assert r.returncode!=0 and 'hard failure failed to hold guest' in r.stdout,r.stdout+r.stderr
  results[profile]={'exitCode':r.returncode,'output':r.stdout}
 report={'state':'passed-with-expected-negative','results':results,'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in sources+[fixture,Path(__file__)]},'generatedSHA256':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()},'limits':'Ideal asynchronous clocks, joint reset; finite bus guards and two-record capacity. No unbounded host queue, stable native metadata claim, physical CDC/reset or guest/media qualification.'}
 (ROOT/'research/companion/diagnostic-target/integration-guards-results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(results,indent=2))
if __name__=='__main__':main()
