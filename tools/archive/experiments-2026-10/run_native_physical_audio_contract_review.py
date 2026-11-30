#!/usr/bin/env python3
"""One guarded read-only STA experiment over frozen audio-r2; never build."""
import argparse,hashlib,json,os,subprocess,tarfile,time
from datetime import datetime,timezone
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);a=ap.parse_args();r=a.root.resolve()
 prep=json.loads((r/'audio-physical-contract-preparation.json').read_text());script=r/'audit-native-audio-contract.tcl'
 assert sha(script)==prep['scriptSHA256'];assert sha(r/'build/quartus-input-manifest.json')==prep['sourceManifestSHA256']
 assert json.loads((r/'stage-fit/status.json').read_text())['state']=='completed'
 inputs=json.loads((r/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
 def verify():
  for n,h in inputs.items():assert sha(r/n)==h,n
 verify()
 assert sha(Path('/home/taualpha/intelFPGA_lite/25.1std/quartus/eda/sim_lib/altera_mf.v'))==prep['vendorModelSHA256']
 ps=subprocess.check_output(['ps','-eo','comm'],text=True).splitlines();assert not any(x.strip() in {'quartus_map','quartus_fit','quartus_sta','quartus_cdb','quartus_sh','quartus_stp'} for x in ps)
 mem=int(next(x for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:')).split()[1])*1024;assert mem>1073741824
 out=r/'audio-physical-contract-review';out.mkdir(exist_ok=False);start=time.monotonic()
 s={'state':'running','pid':os.getpid(),'startedAtUTC':datetime.now(timezone.utc).isoformat(),'scriptSHA256':sha(script),'inputCount':len(inputs),'availableBytes':mem,'limits':'Read-only fitted comparison, no frozen SDC adoption, fit, assembly, deployment or timing acceptance.'}
 def save():(out/'status.json').write_text(json.dumps(s,indent=2)+'\n')
 save()
 try:
  with (out/'tool.log').open('w') as log:subprocess.run(['/home/taualpha/intelFPGA_lite/25.1std/quartus/bin/quartus_sta','-t',str(script)],cwd=r/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
  verify();s['state']='completed-not-adopted'
 except Exception as e:s.update(state='failed',error=str(e))
 s.update(elapsedSeconds=round(time.monotonic()-start,2),completedAtUTC=datetime.now(timezone.utc).isoformat(),reportSHA256={str(p.relative_to(r)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='status.json'});save()
 archive=r/'audio-physical-contract-evidence.tar.gz'
 with tarfile.open(archive,'w:gz') as t:
  for n in list(inputs)+['build/quartus-input-manifest.json','audio-physical-contract-preparation.json','audit-native-audio-contract.tcl','run_native_physical_audio_contract_review.py']+list(s['reportSHA256'])+['audio-physical-contract-review/status.json']:t.add(r/n,arcname=n)
 (r/'audio-physical-contract-archive.json').write_text(json.dumps({'SHA256':sha(archive),'archive':archive.name},indent=2)+'\n')
 print(json.dumps(s),flush=True)
if __name__=='__main__':main()
