#!/usr/bin/env python3
"""Hash-check diagnostic-only mailbox proposal reports; retain failure evidence."""
import argparse,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def paths(p):
 rows=[]
 for line in p.read_text().splitlines():
  f=[v.strip() for v in line.split(';')[1:-1]]
  if len(f)==8 and re.fullmatch(r'[+-]?\d+\.\d+',f[0]):
   rows.append(dict(zip(['slackNs','from','to','launchClock','latchClock','relationshipNs','clockSkewNs','dataDelayNs'],f)))
 return rows
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--variant',choices=['v1','v2'],default='v1');a=parser.parse_args()
 root=ROOT/'build/diagnostic-map-v8-retrieved';folder='mailbox-proposal-v2' if a.variant=='v2' else 'mailbox-proposal';raw=root/folder
 status=json.loads((raw/'status.json').read_text());assert status['state']=='completed-diagnostic-only-not-adopted'
 for n,h in status['reportSHA256'].items():assert sha(raw/n)==h,n
 inputs=json.loads((root/'inputs.json').read_text())
 for n,h in inputs.items():assert sha(root/'project'/n)==h,n
 preparation=ROOT/'research/companion/diagnostic-target'/('mailbox-proposal-v2-preparation.json' if a.variant=='v2' else 'mailbox-proposal-preparation.json')
 spec=json.loads(preparation.read_text());assert spec['scriptSHA256']==status['scriptSHA256']
 rows=[]
 for i,item in enumerate(spec['mailboxes']):
  setup=paths(raw/f'bundle-{i}-setup.rpt');hold=paths(raw/f'bundle-{i}-hold.rpt');assert setup,item['scope']
  assert {float(r['relationshipNs']) for r in setup}=={item['clockAwareMaxNs']}
  assert all(r['from'].startswith(item['scope']+'|held_data[') and r['to'].startswith(item['scope']+'|dst_data[') for r in setup+hold)
  if a.variant=='v2':assert not hold,'Hold-only exclusion did not apply'
  rows.append({**item,'minimumReportedSetupNs':min(float(r['slackNs']) for r in setup),'minimumReportedHoldNs':min((float(r['slackNs']) for r in hold),default=None),'reportedSetupPaths':setup,'reportedHoldPaths':hold})
 globals={k:paths(raw/f'global-{k}.rpt') for k in ['setup','hold','recovery','removal']}
 result={'state':'reviewed-diagnostic-only-not-adopted','variant':a.variant,'status':status,'preparationSHA256':sha(preparation),'mailboxes':rows,
 'globalMinimumReportedSlackNs':{k:min((float(r['slackNs']) for r in v),default=None) for k,v in globals.items()},'globalWorstPaths':{k:v[:3] for k,v in globals.items()},
 'bundleHoldTreatment':'Exact hold-only exclusions; absence of hold paths is not measured positive hold slack' if a.variant=='v2' else 'Clock-aware zero-min-delay still retains source/destination clock latency; negative hold reports retained',
 'sourceSHA256':{'tools/review_diagnostic_mailbox_proposal.py':sha(Path(__file__))},'limits':'DefaultSlow85 unplaced, reported path subset. No frozen constraints changed, no physical routing/skew/setup/hold/powerup/reset/I/O/packing/device closure. Positive bundle setup does not qualify remaining paths.'}
 dest=ROOT/'research/companion/diagnostic-target'/(folder+'-results.json');dest.write_text(json.dumps(result,indent=2)+'\n');print(result['globalMinimumReportedSlackNs'])
if __name__=='__main__':main()
