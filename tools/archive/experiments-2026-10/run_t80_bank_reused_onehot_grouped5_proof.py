#!/usr/bin/env python3
"""Run actual T80 paired profiles for the r12 grouped5-priority ID16 selector."""
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    baseline=Path(sys.argv[1]).resolve();ghdl=sys.argv[2];runtime=Path(sys.argv[3]).resolve()
    out=Path(tempfile.mkdtemp(prefix='native-cpu-bank-grouped-r12-',dir=ROOT/'build'))
    rows={}; logs={}
    for profile in ['block','extended','ports','instruction','interrupt','negative-instruction']:
        neg=profile=='negative-instruction'; fixture='instruction' if neg else profile
        dest=out/profile
        cmd=['python3',str(ROOT/'tools/test_t80_bank_reused_onehot_grouped5_cpu.py'),'--baseline',str(baseline),'--output',str(dest),'--ghdl',ghdl,'--runtime-root',str(runtime),'--fixture',fixture]
        if profile not in ['block']:cmd.append('--skip-bank-oracle')
        if neg:cmd.append('--negative')
        cp=subprocess.run(cmd,capture_output=True,text=True,timeout=900)
        logs[profile]=cp.stdout+cp.stderr
        result=json.loads((dest/'results.json').read_text())
        if neg:
            assert cp.returncode and result['state']=='failed' and 'Combined CPU WZ mismatch' in result['output']
        else:
            assert cp.returncode==0 and result['state']=='passed'
        rows[profile]={'returnCode':cp.returncode,'state':result['state'],'resultsSHA256':sha(dest/'results.json'),'runLogSHA256':sha(dest/'run.log'),'generatedSHA256':result['generatedSHA256'],'WZCaptureCounts':result.get('wzCaptureCounts')}
        print(profile+' complete',flush=True)
    result={'state':'passed-grouped5-priority-r12-paired-actual-T80','profiles':rows,'transformSHA256':sha(ROOT/'tools/prepare_t80_bank_reused_onehot_grouped5.py'),'runnerSHA256':sha(ROOT/'tools/test_t80_bank_reused_onehot_grouped5_cpu.py'),'priorityOracleSHA256':sha(ROOT/'tools/test_t80_bank_onehot_grouped5_priority.py'),'limits':'Finite defined-binary priority oracle and paired actual T80 traces; no full opcode/metavalue/device or mapped timing claim.'}
    path=ROOT/'research/companion/diagnostic-target/native-cpu-bank-grouped-r12-proof.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'state':result['state'],'proof':str(path),'output':str(out)},indent=2))
if __name__=='__main__':main()
