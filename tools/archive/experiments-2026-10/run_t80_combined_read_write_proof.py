#!/usr/bin/env python3
"""New combined CPU traces; hash-bound reuse of unchanged exhaustive blocks."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
from prepare_t80_combined_read_write import reg_transform

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args();root=a.root.resolve()
ghdl='/tmp/spectrumdeck-vhdl-tools/runtime/usr/bin/ghdl'
env=dict(os.environ,LD_LIBRARY_PATH='/tmp/spectrumdeck-vhdl-tools/runtime/usr/lib/x86_64-linux-gnu',GHDL_PREFIX='/tmp/spectrumdeck-vhdl-tools/runtime/usr/lib/ghdl/mcode')
reuse=json.loads((root/'proof-reuse.json').read_text());assert reuse['state']=='reviewed-exact-independent-block-proof-reuse'
reg=re.sub(r'\bT80_Reg\b','T80_Reg_WB',reg_transform((root/'baseline/T80_Reg.vhd').read_text()))
assert hashlib.sha256(reg.encode()).hexdigest()==reuse['writeOracle']['candidateSHA256']
result={'state':'running','reuse':reuse,'reuseSHA256':sha(root/'proof-reuse.json'),'inputSHA256':{str(q.relative_to(root)):sha(q) for folder in ['tools','tests','baseline'] for q in (root/folder).rglob('*') if q.is_file() and '__pycache__' not in str(q)},'ghdlSHA256':sha(Path(ghdl).resolve()),'cases':{}}
def save():(root/'proof-results.json').write_text(json.dumps(result,indent=2)+'\n')
save()
try:
 for profile in ['negative','block','extended','ports','instruction','interrupt']:
  out=root/('cpu-'+profile);log=root/('cpu-'+profile+'.log')
  cmd=['python3',str(root/'tools/test_t80_combined_read_write_cpu.py'),'--baseline',str(root/'baseline'),'--output',str(out),'--ghdl',ghdl,'--runtime-root','/tmp/spectrumdeck-vhdl-tools/runtime','--fixture','instruction' if profile=='negative' else profile]
  if profile=='negative':cmd.append('--negative')
  proc=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=600)
  log.write_text('$ '+' '.join(cmd)+'\n'+proc.stdout+proc.stderr)
  r=json.loads((out/'results.json').read_text())
  if profile=='negative':
   assert proc.returncode!=0 and r['state']=='failed' and 'Combined CPU WZ mismatch' in (out/'run.log').read_text(),'Wrong negative failure'
   result['negative']={'state':'expected-read-selector-mutation-detected','resultsSHA256':sha(out/'results.json'),'logSHA256':sha(out/'run.log')}
  else:
   assert proc.returncode==0 and r['state']=='passed','Paired CPU failed '+profile
   result['cases'][profile]={k:v for k,v in r.items() if k!='output'}
  save();print(profile+' completed',flush=True)
 result['state']='passed-combined-read-write-regressions'
except Exception as e:result.update(state='failed',error=str(e));raise
finally:
 result['evidenceSHA256']={str(q.relative_to(root)):sha(q) for q in root.rglob('*') if q.is_file() and q.name!='proof-results.json' and '__pycache__' not in str(q) and q.suffix!='.cf'};save()
print(result['state'],flush=True)
