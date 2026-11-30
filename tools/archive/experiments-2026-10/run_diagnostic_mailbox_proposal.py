#!/usr/bin/env python3
"""Run the source-bound mailbox proposal, never modifying frozen SDC."""
import argparse,hashlib,json,subprocess,time
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=Path);p.add_argument('--quartus-bin',required=True,type=Path);p.add_argument('--variant',choices=['v1','v2'],default='v1');a=p.parse_args();root=a.root.resolve()
 inputs=json.loads((root/'inputs.json').read_text());prior=json.loads((root/'analysis/status.json').read_text());assert prior['state']=='completed'
 def verify():
  for n,h in inputs.items():assert sha(root/'project'/n)==h,n
 verify();script=root/('audit-mailboxes-v2.tcl' if a.variant=='v2' else 'audit-mailboxes.tcl');preparation=json.loads((root/('mailbox-proposal-v2-preparation.json' if a.variant=='v2' else 'mailbox-proposal-preparation.json')).read_text());assert sha(script)==preparation['scriptSHA256']
 out=root/('mailbox-proposal-v2' if a.variant=='v2' else 'mailbox-proposal');out.mkdir(exist_ok=False);start=time.monotonic()
 status={'state':'running','scope':'exact10mailbox clock-aware setup maxima and held-through-ack hold-only treatment;20first-stage-only control scopes' if a.variant=='v2' else 'exact10mailbox clock-aware max/min and20first-stage-only control exceptions, diagnostic memory only','variant':a.variant,'inputManifestSHA256':sha(root/'inputs.json'),'scriptSHA256':sha(script),'runnerSHA256':sha(Path(__file__)),'mapStatusSHA256':sha(root/'analysis/status.json')}
 (out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
 try:
  with (out/'audit.log').open('w') as log:subprocess.run([str(a.quartus_bin/'quartus_sta'),'-t',str(script)],cwd=root/'project',stdout=log,stderr=subprocess.STDOUT,check=True)
  verify();status['state']='completed-diagnostic-only-not-adopted'
 except Exception as e:status.update(state='failed',error=str(e))
 status.update(elapsedSeconds=round(time.monotonic()-start,2),reportSHA256={f.name:sha(f) for f in out.iterdir() if f.is_file() and f.name!='status.json'})
 (out/'status.json').write_text(json.dumps(status,indent=2)+'\n');print(json.dumps(status));return 0 if status['state'].startswith('completed') else 1
if __name__=='__main__':raise SystemExit(main())
