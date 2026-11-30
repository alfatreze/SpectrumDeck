#!/usr/bin/env python3
"""Guest interlock trace and intentional unsafe busy-commit counterexample."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/'build/companion-guest-launch-test';out.mkdir(parents=True,exist_ok=True)
    source=ROOT/'src/fpga/core/companion_guest_launch_control.sv'
    fixture=ROOT/'tests/tb_companion_guest_launch.sv';text=source.read_text()
    results={}
    for name in ['positive','busy-commit-negative']:
        work=out/name;work.mkdir(exist_ok=True);generated=work/'gate-at-run.sv'
        anchor="verified==3'b111 && transport_idle"
        assert text.count(anchor)==1
        generated.write_text(text if name=='positive' else text.replace(anchor,"verified==3'b111"))
        exe=work/'test.vvp'
        c=subprocess.run(['iverilog','-g2012','-s','tb_companion_guest_launch','-o',str(exe),str(fixture),str(generated),'src/fpga/core/reset_release.sv'],cwd=ROOT,capture_output=True,text=True)
        (work/'compile.log').write_text(c.stdout+c.stderr);c.check_returncode()
        run=subprocess.run(['vvp',str(exe)],cwd=work,capture_output=True,text=True,timeout=30)
        (work/'run.log').write_text(run.stdout+run.stderr)
        if name=='positive':assert run.returncode==0 and 'PASS guest launch interlock' in run.stdout,run.stdout+run.stderr
        else:assert run.returncode!=0 and 'commit qualification mismatch' in run.stdout,run.stdout+run.stderr
        results[name]={'exitCode':run.returncode,'output':run.stdout.strip()}
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    files=[source,fixture,ROOT/'src/fpga/core/reset_release.sv',Path(__file__).resolve(),ROOT/'tests/tb_t80_guest_hold.vhd']
    report={'state':'passed-with-expected-negative','results':results,'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in files},'vectorsSHA256':sha(out/'positive/guest-reset-vectors.txt'),
      'limits':'Isolated supervisor-to-guest reset interlock under ideal clocks. Caller-supplied ROM/media/profile validation flags are not media qualification. Counter saturation boundary seeded. Actual T80 trace replay and integrated Pico/full-core binding remain separate gates; no physical CDC/reset/guest deployment claim.'}
    (ROOT/'research/companion/diagnostic-target/guest-launch-results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(results,indent=2))
if __name__=='__main__':main()
