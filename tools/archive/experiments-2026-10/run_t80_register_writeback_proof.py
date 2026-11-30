#!/usr/bin/env python3
"""VM proof orchestrator; preserve source, logs, hashes and negative outcomes."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
from prepare_t80_register_writeback import reg_transform

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args();root=a.root.resolve()
ghdl='/tmp/spectrumdeck-vhdl-tools/runtime/usr/bin/ghdl'
env=dict(os.environ,LD_LIBRARY_PATH='/tmp/spectrumdeck-vhdl-tools/runtime/usr/lib/x86_64-linux-gnu',GHDL_PREFIX='/tmp/spectrumdeck-vhdl-tools/runtime/usr/lib/ghdl/mcode')
result={'state':'running','inputSHA256':{str(q.relative_to(root)):sha(q) for folder in ['tools','tests','baseline'] for q in (root/folder).rglob('*') if q.is_file() and '__pycache__' not in str(q)},'ghdlSHA256':sha(Path(ghdl).resolve()),'cases':{}}
def save(): (root/'proof-results.json').write_text(json.dumps(result,indent=2)+'\n')
def run(cmd,cwd,log):
 proc=subprocess.run(cmd,cwd=cwd,env=env,capture_output=True,text=True,timeout=600)
 with log.open('a') as f:f.write('$ '+' '.join(map(str,cmd))+'\n'+proc.stdout+proc.stderr)
 return proc
save()
try:
 for negative in [False,True]:
  out=root/('register-negative' if negative else 'register-positive');out.mkdir();log=out/'run.log'
  original=(root/'baseline/T80_Reg.vhd').read_text();candidate=reg_transform(original)
  if negative:candidate=candidate.replace("if DIRSet='1' then","if DIRSet='1' and CEN='1' then")
  candidate=re.sub(r'\bT80_Reg\b','T80_Reg_WB',candidate)
  (out/'T80_Reg.vhd').write_text(original);(out/'T80_Reg_WB.vhd').write_text(candidate)
  commands=[[ghdl,'-a','--std=08','T80_Reg.vhd','T80_Reg_WB.vhd',str(root/'tests/tb_t80_register_writeback.vhd')],[ghdl,'-e','--std=08','tb_t80_register_writeback'],[ghdl,'-r','--std=08','tb_t80_register_writeback','--assert-level=error','--ieee-asserts=disable-at-0']]
  for i,cmd in enumerate(commands):
   proc=run(cmd,out,log)
   if proc.returncode:
    assert negative and i==2 and 'Register writeback or restore mismatch' in proc.stdout+proc.stderr,'Unexpected register test failure'
    break
  else: assert not negative,'Negative observer failed to detect mutation'
  if not negative:assert 'PASS 8192' in log.read_text() and 'PASS 131072' in log.read_text()
  result['cases'][out.name]={'state':'expected-negative-detected' if negative else 'passed','logSHA256':sha(log),'candidateSHA256':sha(out/'T80_Reg_WB.vhd')};save();print(out.name+' completed',flush=True)
 for profile in ['block','extended','ports','instruction','interrupt']:
  out=root/('cpu-'+profile);log=root/('cpu-'+profile+'.log')
  cmd=['python3',str(root/'tools/test_t80_register_writeback_cpu.py'),'--baseline',str(root/'baseline'),'--output',str(out),'--ghdl',ghdl,'--runtime-root','/tmp/spectrumdeck-vhdl-tools/runtime','--fixture',profile]
  proc=run(cmd,root,log);assert proc.returncode==0,'Paired CPU failed '+profile
  r=json.loads((out/'results.json').read_text());assert r['state']=='passed';result['cases'][profile]=r;save();print(profile+' completed',flush=True)
 result['state']='passed-register-writeback-regressions'
except Exception as e:result.update(state='failed',error=str(e));raise
finally:
 result['evidenceSHA256']={str(q.relative_to(root)):sha(q) for q in root.rglob('*') if q.is_file() and q.name!='proof-results.json' and '__pycache__' not in str(q) and q.suffix not in ['.cf']};save()
print(result['state'],flush=True)
