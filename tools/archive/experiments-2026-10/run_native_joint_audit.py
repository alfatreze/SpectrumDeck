#!/usr/bin/env python3
"""Wait for this candidate's map, then audit only; never fit automatically."""
import argparse,hashlib,json,subprocess,time
from pathlib import Path
from datetime import datetime,timezone
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--recovery',action='store_true');a=p.parse_args();r=a.root.resolve()
 out=r/('map-audit-recovery-worker' if a.recovery else 'map-audit-worker');out.mkdir(exist_ok=False)
 status={'state':'waiting-for-map','startedAtUTC':datetime.now(timezone.utc).isoformat(),'pid':__import__('os').getpid()}
 def save():(out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
 save()
 try:
  while True:
   dependency=json.loads((r/'stage-map/status.json').read_text())
   if dependency['state']!='running':break
   time.sleep(10)
  if a.recovery:
   assert dependency['state']=='failed' and dependency.get('error')=='Frozen drift: src/fpga/ap_core.qsf',dependency
   assert json.loads((r/'map-input-metadata-review.json').read_text())['state']=='reviewed-version-label-only-restored-original'
   assert 'Analysis & Synthesis was successful' in (r/'stage-map/tool.log').read_text()
  else:assert dependency['state']=='completed',dependency
  inputs=json.loads((r/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
  def verify():
   for n,h in inputs.items():assert sha(r/n)==h,'Frozen input drift: '+n
  verify();status['state']='running';save()
  for name in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_native_fullcore_pad.tcl','audit_cpu_consumers.tcl','audit_fdc_consumers.tcl']:
   binary='quartus_cdb' if name.endswith('_pad.tcl') else 'quartus_sta'
   with (out/(name+'.log')).open('w') as f:subprocess.run(['/home/taualpha/intelFPGA_lite/25.1std/quartus/bin/'+binary,'-t',str(r/name)],cwd=r/'src/fpga',stdout=f,stderr=subprocess.STDOUT,check=True)
   assert 'Ignored -post_map option' not in (out/(name+'.log')).read_text(errors='replace'),'Unexpected fallback to fitted netlist'
   verify()
  status['state']='completed'
 except Exception as e:status.update(state='failed',error=str(e))
 status['completedAtUTC']=datetime.now(timezone.utc).isoformat()
 status['reportSHA256']={str(p.relative_to(r)):sha(p) for folder in [out,r/'map-audit',r/'map-clock-review',r/'map-pad-powerup-review',r/'cpu-consumer-review',r/'fdc-consumer-review'] for p in folder.rglob('*') if p.is_file() and p.name!='status.json'}
 status['toolSHA256']={n:sha(r/n) for n in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_native_fullcore_pad.tcl','audit_cpu_consumers.tcl','audit_fdc_consumers.tcl']}
 save();print(json.dumps(status),flush=True)
if __name__=='__main__':main()
