#!/usr/bin/env python3
"""Run exhaustive bank and paired CPU proofs for the r7 one-hot read candidate."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--ghdl',required=True);p.add_argument('--runtime-root',type=Path,required=True);a=p.parse_args()
    root=a.root.resolve();base=root/'baseline';out=root/'results';out.mkdir(exist_ok=False)
    runtime=a.runtime_root.resolve();env=dict(os.environ,LD_LIBRARY_PATH=str(runtime/'usr/lib/x86_64-linux-gnu'),GHDL_PREFIX=str(runtime/'usr/lib/ghdl/mcode'))
    result={'state':'running','cases':{},'negative':{},'toolSHA256':{'transform':sha(root/'tools/prepare_t80_bank_reused_onehot.py'),'runner':sha(Path(__file__))},'baselineSHA256':{str(q.relative_to(base)):sha(q) for q in base.rglob('*') if q.is_file()},'limits':'Defined-binary exhaustive bank oracle and finite paired actual CPU traces; no full opcode/mode, physical timing, or device claim.'}
    try:
      for profile in ['negative','block','extended','ports','instruction','interrupt']:
        folder=out/profile;log=out/(profile+'.log');fixture='instruction' if profile=='negative' else profile
        cmd=['python3',str(root/'tools/test_t80_bank_reused_onehot_cpu.py'),'--baseline',str(base),'--output',str(folder),'--ghdl',a.ghdl,'--runtime-root',str(runtime),'--fixture',fixture]
        if profile!='block':cmd.append('--skip-bank-oracle')
        if profile=='negative':cmd.append('--negative')
        proc=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=900)
        log.write_text('$ '+' '.join(cmd)+'\n'+proc.stdout+proc.stderr)
        if not (folder/'results.json').exists():
          result.update(state='failed',error='subprocess exited before producing results.json',failedProfile=profile,returnCode=proc.returncode,logSHA256=sha(log))
          (root/'proof.json').write_text(json.dumps(result,indent=2)+'\n')
          raise RuntimeError('subprocess exited before producing results.json: '+profile)
        trial=json.loads((folder/'results.json').read_text())
        if profile=='negative':
          assert proc.returncode!=0 and trial['state']=='failed' and 'Combined CPU WZ mismatch' in (folder/'run.log').read_text()
          result['negative']={'state':'expected-read-selector-mutation-detected','resultsSHA256':sha(folder/'results.json'),'runLogSHA256':sha(folder/'run.log')}
        else:
          assert proc.returncode==0 and trial['state']=='passed'
          result['cases'][profile]={k:v for k,v in trial.items() if k!='output'}
        (root/'proof.json').write_text(json.dumps(result,indent=2)+'\n')
        print(profile+' complete',flush=True)
      result['state']='passed'
    except Exception as e:
      result.update(state='failed',error=str(e));raise
    finally:
      result['evidenceSHA256']={str(q.relative_to(root)):sha(q) for q in root.rglob('*') if q.is_file() and q.name!='proof.json' and '__pycache__' not in str(q) and q.suffix not in ['.cf']}
      (root/'proof.json').write_text(json.dumps(result,indent=2)+'\n')
    print('passed',flush=True)
if __name__=='__main__':main()
