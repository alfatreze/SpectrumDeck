#!/usr/bin/env python3
"""One read-only reference audit; preserve inputs, no build/constraint changes."""
import argparse,json,hashlib,subprocess,tarfile,os
from pathlib import Path
from datetime import datetime,timezone

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args();r=a.root.resolve()
 assert json.loads((r/'stage-map/status.json').read_text())['state']=='completed'
 inputs=json.loads((r/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
 def verify():
  for n,h in inputs.items():assert sha(r/n)==h,n
 verify();ps=subprocess.check_output(['ps','-eo','comm'],text=True);assert not any(l.strip() in ['quartus_map','quartus_fit','quartus_sta','quartus_cdb','quartus_sh','quartus_stp'] for l in ps.splitlines())
 mem=int(next(l for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')).split()[1])*1024;assert mem>1073741824
 out=r/'cpu-f2-map-reference';out.mkdir(exist_ok=False);s={'state':'running','pid':os.getpid(),'startedAtUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':inputs,'manifestSHA256':sha(r/'build/quartus-input-manifest.json'),'availableBytes':mem}
 def save():(out/'status.json').write_text(json.dumps(s,indent=2)+'\n')
 save()
 try:
  with (out/'tool.log').open('w') as log:subprocess.run(['/home/taualpha/intelFPGA_lite/25.1std/quartus/bin/quartus_sta','-t',str(r/'audit_cpu_f2_map_reference.tcl')],cwd=r/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
  verify();s.update(state='completed',completedAtUTC=datetime.now(timezone.utc).isoformat(),reportSHA256={str(q.relative_to(r)):sha(q) for q in out.rglob('*') if q.is_file() and q.name!='status.json'});save()
  files=list(s['reportSHA256'])+['cpu-f2-map-reference/status.json','audit_cpu_f2_map_reference.tcl','run_native_cpu_f2_reference.py','build/quartus-input-manifest.json']
  with tarfile.open(r/'cpu-f2-map-reference-evidence.tar.gz','w:gz') as t:
   for n in files:t.add(r/n,arcname=n)
  (r/'cpu-f2-map-reference-archive.json').write_text(json.dumps({'SHA256':sha(r/'cpu-f2-map-reference-evidence.tar.gz')},indent=2)+'\n')
 except Exception as e:s.update(state='failed',error=str(e));save();raise
 print(s['state'])
if __name__=='__main__':main()
