#!/usr/bin/env python3
"""Hash-verify OSD supplemental evidence and retain every reported corner slack."""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 raw=ROOT/'build/osd-supplement-retrieved';e=ROOT/'research/companion/supervisor-osd-port'
 v=json.loads((raw/'build/osd-supplement-verification.json').read_text())
 for n,h in v['reportSHA256'].items():assert sha(raw/n)==h,n
 assert len(v['inputSHA256'])==204
 previous=json.loads((e/'map-review.json').read_text())['inputSHA256'];assert v['inputSHA256']==previous
 status=json.loads((raw/'build/osd-supplement-status.json').read_text());assert status['state']=='completed'
 stages={}
 for name in ('enabled-data-map-review','supervisor-map-endpoint-review','register-clock-source-review'):
  s=json.loads((raw/'build'/name/'status.json').read_text());assert s['state']=='completed'
  for n,h in s['reportSHA256'].items():assert sha(raw/n)==h,n
  if 'unchangedInputs' in s:assert s['unchangedInputs']==204
  timings={};coverage={}
  for p in (raw/'build'/name).rglob('*.rpt'):
   text=p.read_text();m=re.search(r'Worst case slack is ([+-]?\d+\.\d+)',text)
   if m:timings[str(p.relative_to(raw/'build'/name))]=float(m[1])
   if p.name=='coverage.rpt':
    checks={}
    for l in text.splitlines():
     f=[x.strip() for x in l.split(';')[1:-1]]
     if len(f)==2 and f[1].isdigit():checks[f[0]]=int(f[1])
    for label in ('no_clock','multiple_clock','generated_clock'):assert checks[label]==0
    coverage[str(p.relative_to(raw/'build'/name))]=checks
  stages[name]={'status':s,'timingSlackNs':timings,'coverage':coverage}
 corner_root=raw/'build/supervisor-map-endpoint-review'
 for mode in ('baseline','strict'):
  for corner in ('slow-1100mV-0C','slow-1100mV-85C','fast-1100mV-0C','fast-1100mV-85C'):
   for scope in ('osd','supervisor'):
    for direction in ('input','output'):
     for check in ('setup','hold'):assert (corner_root/mode/corner/f'{scope}-{direction}-{check}.rpt').exists()
 result={'state':'supplemental-unplaced-evidence-reviewed','reportCount':len(v['reportSHA256']),'inputCount':204,'inputSHA256':v['inputSHA256'],'reportSHA256':v['reportSHA256'],'flow':status,'stages':stages,'qualification':'All requested baseline/strict four-corner unplaced endpoint reports retained. OSD/supervisor setup positive; OSD Slow0 hold-.052ns remains a physical placement gate. Strict CPU/sound/SAA/disk/TAP failures persist; proposed data-only exceptions are diagnostics, not adopted. No fit, timing closure or device qualification follows from audit completion.'}
 (e/'supplement-review.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'reports':result['reportCount'],'inputs':204,'corners':len(stages['supervisor-map-endpoint-review']['coverage']),'states':{n:r['status']['state'] for n,r in stages.items()}},indent=2))
if __name__=='__main__':main()
