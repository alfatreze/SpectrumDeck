#!/usr/bin/env python3
"""Read-only fitted audits and verified evidence archive; never fit or deploy."""
import argparse,hashlib,json,os,subprocess,tarfile,shutil
from pathlib import Path
from datetime import datetime,timezone

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args();r=a.root.resolve()
 inputs=json.loads((r/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
 def verify():
  for n,h in inputs.items():assert sha(r/n)==h,'Frozen input drift: '+n
 verify();fit=json.loads((r/'stage-fit/status.json').read_text());assert fit['state']=='completed'
 for n,h in fit['reportSHA256'].items():assert sha(r/n)==h,n
 mem=int(next(x for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:')).split()[1])*1024;assert mem>1073741824
 jobs=[x for x in subprocess.check_output(['ps','-eo','pid,comm'],text=True).splitlines() if any(y in x.split()[1:] for y in ['quartus_map','quartus_fit','quartus_sta','quartus_cdb','quartus_sh','quartus_stp'])];assert not jobs,jobs
 out=r/'physical-audit-worker';out.mkdir(exist_ok=False)
 s={'state':'running','pid':os.getpid(),'startedAtUTC':datetime.now(timezone.utc).isoformat(),'availableBytes':mem,'fitCompletedAtUTC':fit['completedAtUTC'],'inputManifestSHA256':sha(r/'build/quartus-input-manifest.json'),'limits':'Read-only fitted reports under unchanged ordinary constraints. No fit, assembly, deployment or closure acceptance.'}
 def save():(out/'status.json').write_text(json.dumps(s,indent=2)+'\n')
 save()
 try:
  snapshots=out/'fit-at-start'
  for n,h in fit['reportSHA256'].items():
   q=snapshots/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(r/n,q);assert sha(q)==h
  shutil.copy2(r/'stage-fit/status.json',out/'fit-status-at-start.json')
  scripts=['audit_native_fullcore_map_physical.tcl','audit_native_fullcore_clocks_physical.tcl','audit_native_fullcore_pad_physical.tcl','audit_cpu_consumers_physical.tcl','audit_fdc_consumers_physical.tcl','audit_native_fullcore_fitted_pll.tcl']
  s['toolsSHA256']={n:sha(r/'physical-audit-tools'/n) for n in scripts};s['driverSHA256']=sha(Path(__file__));save()
  for name in scripts:
   s['activeAudit']=name;save()
   binary='quartus_cdb' if '_pad_' in name or '_pll.' in name else 'quartus_sta'
   with (out/(name+'.log')).open('w') as log:subprocess.run(['/home/taualpha/intelFPGA_lite/25.1std/quartus/bin/'+binary,'-t',str(r/'physical-audit-tools'/name)],cwd=r/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
   verify()
  files=set(inputs)|{'build/quartus-input-manifest.json','map-review.json','native-fullcore-firmware-rebuild.json','fit-launch.json','stage-fit/status.json'}
  for folder in [out,r/'physical-audit-tools',*r.glob('fitted-*')]:
   if folder.is_dir():files.update(str(q.relative_to(r)) for q in folder.rglob('*') if q.is_file() and q!=out/'status.json')
  s.update(state='completed',completedAtUTC=datetime.now(timezone.utc).isoformat(),reportSHA256={n:sha(r/n) for n in sorted(files)},inputCount=len(inputs));s.pop('activeAudit',None);save()
  archive=r/'joint-physical-evidence.tar.gz'
  with tarfile.open(archive,'w:gz') as t:
   for n in sorted(files|{'physical-audit-worker/status.json'}):t.add(r/n,arcname=n)
  (r/'joint-physical-archive.json').write_text(json.dumps({'archive':archive.name,'SHA256':sha(archive)},indent=2)+'\n')
 except Exception as e:
  s.update(state='failed',error=str(e),completedAtUTC=datetime.now(timezone.utc).isoformat());save();raise
 print(json.dumps({k:v for k,v in s.items() if k!='reportSHA256'}),flush=True)
if __name__=='__main__':main()
