#!/usr/bin/env python3
"""Check candidate admission lifetime against extracted, unchanged legacy FSM."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/'build/companion-legacy-exclusion-test'
    out.mkdir(parents=True,exist_ok=True)
    subprocess.run(['python3','tools/extract_ioctl_test.py'],cwd=ROOT,check=True)
    extracted=out/'ioctl-at-run.sv'
    extracted.write_bytes((ROOT/'build/bridge-mailbox-test/ioctl-under-test.svh').read_bytes())
    sources=[ROOT/'src/fpga/core/companion_command_broker.sv',ROOT/'tests/tb_companion_legacy_exclusion.sv']
    results={}
    for name,defines in [('positive',[]),('early-release-negative',['-DEARLY_RELEASE'])]:
        exe=out/(name+'.vvp')
        compile_cmd=['iverilog','-g2012',*defines,'-s','tb_companion_legacy_exclusion','-o',str(exe),str(extracted),*[str(p) for p in sources]]
        c=subprocess.run(compile_cmd,cwd=ROOT,capture_output=True,text=True)
        (out/(name+'-compile.log')).write_text(c.stdout+c.stderr)
        c.check_returncode()
        run=subprocess.run(['vvp',str(exe)],cwd=ROOT,capture_output=True,text=True,timeout=30)
        (out/(name+'.log')).write_text(run.stdout+run.stderr)
        if name=='positive':assert run.returncode==0 and 'PASS actual legacy exclusion' in run.stdout,run.stdout
        else:assert run.returncode!=0 and 'companion admitted during legacy lifetime' in run.stdout,run.stdout
        results[name]={'exitCode':run.returncode,'output':run.stdout.strip()}
    files=[*sources,extracted,ROOT/'src/fpga/core/core_top.sv',ROOT/'tools/extract_ioctl_test.py',Path(__file__).resolve()]
    report={'state':'passed-with-expected-negative','results':results,'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},'limits':'Admission exclusion only. Actual extracted legacy loader with modeled host receipt/completion and constant BRAM/ram_ready; no legacy command rerouting, real APF contention, physical CDC, occupied reset, guest execution or device qualification. Candidate lifetime is test wiring, not production adoption.'}
    p=ROOT/'research/companion/diagnostic-target/legacy-exclusion-review.json'
    p.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(results,indent=2))
if __name__=='__main__':main()
