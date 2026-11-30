#!/usr/bin/env python3
"""Run one recorded SignalTap build stage in the isolated candidate only."""
import argparse,hashlib,json,os,subprocess,time
from datetime import datetime,timezone
from pathlib import Path

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--stage',choices=['map','fit','timing','asm'],required=True);a=p.parse_args();r=a.root.resolve();q=Path('/home/taualpha/intelFPGA_lite/25.1std/quartus/bin')
 expected=json.loads((r/'inputs.json').read_text())
 def verify():
  for n,h in expected.items():assert sha(r/'project'/n)==h,'Frozen drift: '+n
 verify()
 out=r/('stage-'+a.stage);out.mkdir(exist_ok=False)
 if a.stage in ['map','fit']:
  mem=int(next(s for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:')).split()[1])*1024
  assert mem>1073741824,mem
  ps=subprocess.run(['ps','-eo','pid,comm'],capture_output=True,text=True).stdout
  jobs=[line for line in ps.splitlines() if any(x in line.split()[1:] for x in ['quartus_map','quartus_fit','quartus_sta','quartus_stp','quartus_sh','quartus_cdb'])]
  assert not jobs,jobs
 else:mem=None
 if a.stage=='fit':assert json.loads((r/'map-review.json').read_text())['state']=='reviewed-for-measurement-fit-not-timing-acceptance'
 if a.stage=='asm':assert json.loads((r/'assembly-review.json').read_text())['state']=='authorized-measurement-image-with-documented-limitations'
 cmd=[str(q/('quartus_sta' if a.stage=='timing' else 'quartus_'+a.stage))]
 cmd+=['-t','../audit-fitted.tcl'] if a.stage=='timing' else ['diagnostic']
 start=time.monotonic();s={'state':'running','stage':a.stage,'pid':os.getpid(),'startedAtUTC':datetime.now(timezone.utc).isoformat(),'inputManifestSHA256':sha(r/'inputs.json'),'runnerSHA256':sha(Path(__file__)),'command':cmd,'javaMode':'Build-local JAVA_TOOL_OPTIONS=-Xint for bundled debug-fabric generator on this VM','availableBytesBeforeLaunch':mem,'limits':'Isolated SignalTap measurement build; no automatic timing closure, programming or deployment.'}
 def save():(out/'status.json').write_text(json.dumps(s,indent=2)+'\n')
 save()
 try:
  with (out/'tool.log').open('w') as f:subprocess.run(cmd,cwd=r/'project',stdout=f,stderr=subprocess.STDOUT,check=True,env={**os.environ,'JAVA_TOOL_OPTIONS':(os.environ.get('JAVA_TOOL_OPTIONS','')+' -Xint').strip()})
  verify();s['state']='completed'
 except Exception as e:s.update(state='failed',error=str(e))
 s.update(completedAtUTC=datetime.now(timezone.utc).isoformat(),elapsedSeconds=round(time.monotonic()-start,2))
 s['reportSHA256']={str(p.relative_to(r)):sha(p) for folder in [out,r/'project/output_files'] for p in folder.rglob('*') if p.is_file() and p.suffix in ['.rpt','.summary','.log','.sof','.rbf','.sld']}
 save();print(json.dumps(s),flush=True)
 return 0 if s['state']=='completed' else 1
if __name__=='__main__':raise SystemExit(main())
