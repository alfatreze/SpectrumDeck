#!/usr/bin/env python3
"""Package isolated r8 proof inputs, preserving selected joint-r2 baseline."""
import hashlib,json,shutil,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    src=ROOT/'build/native-cpu-bank-onehot-r7-proof-input-5milqdhs'
    assert (src/'baseline/T80.vhd').is_file()
    out=Path(tempfile.mkdtemp(prefix='native-cpu-bank-onehot-r8-proof-input-',dir=ROOT/'build'))
    for name in ['baseline','tests','tools']:
        shutil.copytree(src/name,out/name)
    for name in ['prepare_t80_bank_reused_onehot.py','prepare_t80_bank_reused_onehot_factored.py','prepare_t80_register_writeback.py','prepare_t80_control_cone.py','prepare_t80_operand_routing.py','prepare_t80_block_io.py','test_t80_bank_reused_onehot_factored_cpu.py','test_t80_bank_onehot_factored_priority.py']:
        shutil.copy2(ROOT/'tools'/name,out/'tools'/name)
    runner='''#!/usr/bin/env python3
import argparse,hashlib,json,os,subprocess
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--ghdl',required=True);p.add_argument('--runtime-root',type=Path,required=True);a=p.parse_args()
 root=a.root.resolve();base=root/'baseline';out=root/'results';out.mkdir(exist_ok=False);runtime=a.runtime_root.resolve()
 env=dict(os.environ,LD_LIBRARY_PATH=str(runtime/'usr/lib/x86_64-linux-gnu'),GHDL_PREFIX=str(runtime/'usr/lib/ghdl/mcode'))
 result={'state':'running','cases':{},'negative':{},'priorityOracle':'pending','toolSHA256':{'transform':sha(root/'tools/prepare_t80_bank_reused_onehot_factored.py'),'runner':sha(Path(__file__))},'limits':'Defined-binary exhaustive priority/bank oracle and finite paired actual CPU traces; no full opcode/mode, physical timing or device claim.'}
 try:
  cmd=['python3',str(root/'tools/test_t80_bank_onehot_factored_priority.py')]
  proc=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=60);(out/'priority.log').write_text('$ '+' '.join(cmd)+'\\n'+proc.stdout+proc.stderr)
  assert proc.returncode==0 and 'PASS 1048576' in proc.stdout;result['priorityOracle']={'state':'passed','logSHA256':sha(out/'priority.log')}
  for profile in ['negative','block','extended','ports','instruction','interrupt']:
   folder=out/profile;fixture='instruction' if profile=='negative' else profile
   cmd=['python3',str(root/'tools/test_t80_bank_reused_onehot_factored_cpu.py'),'--baseline',str(base),'--output',str(folder),'--ghdl',a.ghdl,'--runtime-root',str(runtime),'--fixture',fixture]
   if profile!='block':cmd.append('--skip-bank-oracle')
   if profile=='negative':cmd.append('--negative')
   proc=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=900);log=out/(profile+'.log');log.write_text('$ '+' '.join(cmd)+'\\n'+proc.stdout+proc.stderr)
   if not (folder/'results.json').exists(): raise RuntimeError('missing results '+profile)
   trial=json.loads((folder/'results.json').read_text())
   if profile=='negative':
    assert proc.returncode!=0 and trial['state']=='failed' and 'Combined CPU WZ mismatch' in (folder/'run.log').read_text()
    result['negative']={'state':'expected-read-selector-mutation-detected','resultsSHA256':sha(folder/'results.json'),'runLogSHA256':sha(folder/'run.log')}
   else:
    assert proc.returncode==0 and trial['state']=='passed';result['cases'][profile]={k:v for k,v in trial.items() if k!='output'}
   (root/'proof.json').write_text(json.dumps(result,indent=2)+'\\n');print(profile+' complete',flush=True)
  result['state']='passed'
 except Exception as e:result.update(state='failed',error=str(e));raise
 finally:
  result['evidenceSHA256']={str(q.relative_to(root)):sha(q) for q in root.rglob('*') if q.is_file() and q.name!='proof.json' and '__pycache__' not in str(q) and q.suffix not in ['.cf']}
  (root/'proof.json').write_text(json.dumps(result,indent=2)+'\\n')
 print('passed',flush=True)
if __name__=='__main__':main()
'''
    (out/'tools/run_t80_bank_onehot_factored_proof.py').write_text(runner)
    files={str(q.relative_to(out)):sha(q) for q in out.rglob('*') if q.is_file()}
    archive=out.with_suffix('.tar.gz')
    with tarfile.open(archive,'w:gz') as t:
        for q in out.rglob('*'):
            if q.is_file():t.add(q,arcname=str(q.relative_to(out)))
    result={'state':'prepared-proof-only-input','root':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'inputFiles':len(files),'inputSHA256':files,'baselineProofInputSHA256':sha(src.with_suffix('.tar.gz')),'limits':'Proof input only; no map, fit, assembly or deployment.'}
    dest=ROOT/'research/companion/diagnostic-target/native-cpu-bank-onehot-r8-proof-input.json';dest.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['root','archive','archiveSHA256','inputFiles']},indent=2))
if __name__=='__main__':main()
