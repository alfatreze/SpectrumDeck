#!/usr/bin/env python3
"""Recompile proven count/controller oracles against the recovered RTL source."""
import hashlib,json,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';proof=json.loads((ev/'payload-count-compact-proof-results.json').read_text());base=ROOT/'build/diagnostic-payload-count-compact-test'
 out=ROOT/'build/native-payload-recovery-test';out.mkdir(exist_ok=False)
 src=ROOT/'src/fpga/core/companion_payload_buffer.sv';assert sha(src)==proof['generatedSHA256']['candidate-at-run.sv']
 for n in ['controller.sv','oracle.sv','original-at-run.sv','actual-bram.v']:
  assert sha(base/n)==proof['generatedSHA256'][n],n;shutil.copy2(base/n,out/n)
 shutil.copy2(src,out/'candidate-at-run.sv');shutil.copy2(Path(__file__),out/'runner-at-run.py');results={}
 for name in ['controller','oracle','partial-negative']:
  candidate=out/'candidate-at-run.sv'
  if name=='partial-negative':
   candidate=out/'partial-negative.sv';text=src.read_text();assert text.count('partial=bytes[1:0]')==1;candidate.write_text(text.replace('partial=bytes[1:0]','partial=0'))
  fixture=out/('controller.sv' if name=='controller' else 'oracle.sv');exe=out/(name+'.vvp')
  c=subprocess.run(['iverilog','-g2012','-s','tb_companion_payload_buffer','-o',str(exe),str(fixture),str(candidate),str(out/'original-at-run.sv'),str(out/'actual-bram.v')],capture_output=True,text=True);(out/(name+'-compile.log')).write_text(c.stdout+c.stderr);c.check_returncode()
  r=subprocess.run(['vvp',str(exe)],capture_output=True,text=True,timeout=240);(out/(name+'-run.log')).write_text(r.stdout+r.stderr)
  if name=='partial-negative':assert r.returncode!=0 and 'count-oracle' in r.stdout,r.stdout+r.stderr
  else:assert r.returncode==0 and 'PASS balanced' in r.stdout,r.stdout+r.stderr
  results[name]={'exitCode':r.returncode,'output':r.stdout.strip()}
 record={'state':'passed','payloadSHA256':sha(src),'sourceSHA256':{str(src.relative_to(ROOT)):sha(src),str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},'results':results,'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'priorOracleEvidenceSHA256':sha(ev/'payload-count-compact-proof-results.json'),'limits':'Fresh original-vs-recovered function/controller finite ideal-clock replay, same latency/ownership/actual template RAM; not physical timing or full-core device qualification.'}
 (ev/'native-payload-recovery-tests.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(results,indent=2))
if __name__=='__main__':main()
