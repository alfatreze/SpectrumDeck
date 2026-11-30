#!/usr/bin/env python3
"""One isolated full-core measurement stage, with immutable-input/resource guards."""
import argparse,hashlib,json,os,subprocess,time
from datetime import datetime,timezone
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--stage',choices=['map','fit'],required=True);a=p.parse_args();r=a.root.resolve()
 expected=json.loads((r/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
 def verify():
  for n,h in expected.items():assert sha(r/n)==h,'Frozen drift: '+n
 verify();assert json.loads((r/'MEASUREMENT_ONLY.json').read_text())['notForDeployment']
 if a.stage=='fit':
  review=json.loads((r/'map-review.json').read_text())
  assert review['state']=='reviewed-for-measurement-fit-not-timing-acceptance'
  assert review['inputCount']==len(expected) and review['sourceManifestSHA256']==sha(r/'build/quartus-input-manifest.json')
  assert review['mappedROM']['all4096WordsMatch'] and sha(r/review['mappedROM']['MIFRelativePath'])==review['mappedROM']['MIFSHA256']
  firmware=json.loads((r/'native-fullcore-firmware-rebuild.json').read_text())
  assert firmware['state']=='passed-byte-identical-frozen-ROM' and firmware['romSHA256']==sha(r/'src/firmware/firmware.hex')
 out=r/('stage-'+a.stage);out.mkdir(exist_ok=False)
 mem=int(next(s for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:')).split()[1])*1024
 assert mem>1073741824,mem
 ps=subprocess.run(['ps','-eo','pid,comm'],capture_output=True,text=True,check=True).stdout
 jobs=[line for line in ps.splitlines() if any(x in line.split()[1:] for x in ['quartus_map','quartus_fit','quartus_sta','quartus_stp','quartus_sh','quartus_cdb'])];assert not jobs,jobs
 cmd=['/home/taualpha/intelFPGA_lite/25.1std/quartus/bin/quartus_'+a.stage,'--read_settings_files=on','--write_settings_files=off','ap_core']
 s={'state':'running','stage':a.stage,'pid':os.getpid(),'startedAtUTC':datetime.now(timezone.utc).isoformat(),'command':cmd,'availableBytesBeforeLaunch':mem,'runnerSHA256':sha(Path(__file__)),'inputManifestSHA256':sha(r/'build/quartus-input-manifest.json'),'limits':'Full-core physical measurement only. No assembly/deploy or timing-closure claim.'}
 def save():(out/'status.json').write_text(json.dumps(s,indent=2)+'\n')
 save();start=time.monotonic()
 try:
  with (out/'tool.log').open('w') as f:subprocess.run(cmd,cwd=r/'src/fpga',stdout=f,stderr=subprocess.STDOUT,check=True)
  verify();s['state']='completed'
 except Exception as e:s.update(state='failed',error=str(e))
 s.update(completedAtUTC=datetime.now(timezone.utc).isoformat(),elapsedSeconds=round(time.monotonic()-start,2))
 s['reportSHA256']={str(p.relative_to(r)):sha(p) for folder in [out,r/'src/fpga/output_files'] for p in folder.rglob('*') if p.is_file() and p.suffix in ['.rpt','.summary','.log']}
 save();print(json.dumps(s),flush=True)
if __name__=='__main__':main()
