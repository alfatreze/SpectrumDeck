#!/usr/bin/env python3
"""One build dependency worker: reviewed A2 map -> fresh guard -> one fit.

No recurring timer, source edits, assembly, deployment or unrelated-job control.
"""
import argparse,hashlib,json,subprocess,time,os,shutil
from pathlib import Path
from datetime import datetime,timezone
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args();r=a.root.resolve();out=r/'review-fit-once';out.mkdir(exist_ok=False)
 status={'state':'waiting-for-this-map-and-audits','pid':os.getpid(),'startedAtUTC':datetime.now(timezone.utc).isoformat(),'runnerSHA256':sha(Path(__file__)),'runtimeReferenceReported':'Latest full-core1h38m06; earlier1h27m35–4h41m plus reviews/placement variability. No fit/assembly/deploy/timer shortcut.'}
 def save():(out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
 def resource_guard():
  mem=int(next(s for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:')).split()[1])*1024
  ps=subprocess.check_output(['ps','-eo','pid,comm'],text=True)
  jobs=[l for l in ps.splitlines() if any(x in l.split()[1:] for x in ['quartus_map','quartus_fit','quartus_sta','quartus_stp','quartus_sh','quartus_cdb'])]
  return mem,jobs
 save()
 try:
  while True:
   dependency=json.loads((r/'map-audit-worker/status.json').read_text())
   if dependency['state'] in ['completed','failed']:break
   time.sleep(10)
  assert dependency['state']=='completed',dependency
  status['state']='reviewing-immutable-map-ROM-clock-RAM-PAD-constraints';save()
  with (out/'review.log').open('w') as f:subprocess.run(['python3',str(r/'tools/review_native_fullcore_map.py'),'--raw',str(r)],stdout=f,stderr=subprocess.STDOUT,check=True)
  review=r/'research/companion/diagnostic-target/native-fullcore-map-review.json';data=json.loads(review.read_text());assert data['state']=='reviewed-for-measurement-fit-not-timing-acceptance',data['state']
  assert data['mappedROM']['all4096WordsMatch'] and data['RAMClockPins']==926
  assert json.loads((r/'native-fullcore-bindings-results.json').read_text())['state']=='passed'
  assert json.loads((r/'native-payload-recovery-tests.json').read_text())['state']=='passed'
  assert not (r/'stage-fit').exists(),'Fit already attempted'
  shutil.copy2(review,r/'map-review.json');status['reviewSHA256']=sha(review)
  status['state']='waiting-for-fresh-free-VM-guard';save()
  while True:
   mem,jobs=resource_guard()
   if mem>1073741824 and not jobs:break
   time.sleep(30)
  # The stage runner repeats all hashes, >1GiB and exact process-name guards.
  f=(r/'fit-worker.log').open('x');child=subprocess.Popen(['python3',str(r/'run_native_fullcore_stage.py'),'--root',str(r),'--stage','fit'],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
  status.update(state='fit-dispatched',fitPID=child.pid,availableBytesBeforeDispatch=mem);save()
  deadline=time.monotonic()+15
  while time.monotonic()<deadline and not (r/'stage-fit/status.json').exists():
   assert child.poll() is None,'Fit launch failed before status; see fit-worker.log'
   time.sleep(1)
  fit=json.loads((r/'stage-fit/status.json').read_text());assert fit['state'] in ['running','completed'],fit
  status.update(state='fit-started',fitStatus=fit,completedAtUTC=datetime.now(timezone.utc).isoformat());save()
 except Exception as e:
  status.update(state='failed-gate-no-fit-retry',error=str(e),completedAtUTC=datetime.now(timezone.utc).isoformat());save()
 print(json.dumps(status),flush=True)
if __name__=='__main__':main()
