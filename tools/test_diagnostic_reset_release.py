#!/usr/bin/env python3
"""Check actual reset synchronizers; no downstream reset timing exclusion."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--bypass-negative',action='store_true');a=p.parse_args()
 suffix='negative' if a.bypass_negative else 'test';out=ROOT/'build'/('diagnostic-reset-release-'+suffix);out.mkdir(exist_ok=False)
 source=ROOT/'src/fpga/core/reset_release.sv';text=source.read_text()
 if a.bypass_negative:
  anchor='assign reset_n = release_pipe[2];';assert text.count(anchor)==1;text=text.replace(anchor,'assign reset_n = async_reset_n;')
 (out/'reset-at-run.sv').write_text(text);fixture=ROOT/'tests/tb_diagnostic_reset_release.sv';(out/'fixture-at-run.sv').write_bytes(fixture.read_bytes())
 r=subprocess.run(['iverilog','-g2012','-s','tb_diagnostic_reset_release','-o',str(out/'test.vvp'),str(out/'fixture-at-run.sv'),str(out/'reset-at-run.sv')],capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr);assert not r.returncode,r.stderr
 r=subprocess.run(['vvp','-n',str(out/'test.vvp')],capture_output=True,text=True,timeout=10);(out/'run.log').write_text(r.stdout+r.stderr)
 if a.bypass_negative:assert r.returncode and 'reset release edge count' in r.stdout,r.stdout
 else:assert not r.returncode and 'PASS reset release' in r.stdout,r.stdout
 record={'state':'expected-counterexample' if a.bypass_negative else 'passed','result':r.stdout,'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [source,fixture,Path(__file__)]},'generatedSHA256':{f.name:sha(f) for f in out.iterdir() if f.suffix in ['.sv','.log']},'limits':'Finite ideal-clock RTL synchronizer release/stop/phase proof, not analog metastability, recovery/removal MTBF, physical reset distribution or device startup qualification. Only the intended reset-synchronizer async pins are candidates for asynchronous recovery/removal treatment; downstream consumers remain timed. No occupied APF lifetime reset is authorized by this test.'}
 (ROOT/'research/companion/diagnostic-target'/('reset-release-'+suffix+'-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(r.stdout)
if __name__=='__main__':main()
