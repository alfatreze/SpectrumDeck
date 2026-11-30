#!/usr/bin/env python3
"""Verify exact fitted audio comparison; never adopt constraints or accept core."""
from pathlib import Path
import re,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def margin(p):
 t=p.read_text();v=re.findall(r';\s*Slack\s*;\s*(-?\d+\.\d+)',t)
 if v:return min(map(float,v))
 assert any(s in t for s in ['Nothing to report','No paths','0 paths']),str(p)
 return None
def main():
 r=ROOT/'build/native-joint-r2-audio-contract-retrieved';f=r/'audio-physical-contract-review/mailbox-local-and-vendor-clear';prep=json.loads((r/'audio-physical-contract-preparation.json').read_text())
 status=json.loads((r/'audio-physical-contract-review/status.json').read_text());assert status['state']=='completed-not-adopted'
 for n,h in status['reportSHA256'].items():assert sha(r/n)==h,n
 inputs=json.loads((r/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
 for n,h in inputs.items():assert sha(r/n)==h,n
 corners={c.name:{q.stem:margin(q) for q in c.glob('*.rpt')} for c in f.glob('*C')};assert len(corners)==4
 checks=['audio-setup','audio-hold','audio-recovery','audio-removal','audio-local-setup','audio-local-hold','bundle-setup','vendor-stage-setup','vendor-stage-hold','vendor-downstream-recovery','vendor-downstream-removal']
 minimum={k:min(c[k] for c in corners.values()) for k in checks};assert all(v>0 for v in minimum.values())
 text=(f/'constraints.rpt').read_text();counts={k:sum(l.lstrip().startswith('; '+k+' ') for l in text.splitlines()) for k in ['set_false_path','set_max_delay','set_min_delay','set_multicycle_path','set_clock_groups']};assert counts=={'set_false_path':7,'set_max_delay':1,'set_min_delay':0,'set_multicycle_path':0,'set_clock_groups':0}
 rows=[]
 for c in f.glob('*C'):
  for l in (c/'bundle-setup.rpt').read_text().splitlines():
   v=[x.strip() for x in l.split(';')[1:-1]]
   if len(v)==8:
    try:rows.append({'corner':c.name,'slack':float(v[0]),'from':v[1],'to':v[2],'relationship':float(v[5]),'skew':float(v[6]),'delay':float(v[7])})
    except ValueError:pass
 assert len(rows)==28 and all(abs(x['relationship']-prep['clockAwareMaxNs'])<.001 for x in rows)
 maxdata=max(x['delay'] for x in rows);assert maxdata<prep['clockAwareMaxNs']-prep['conservativePeriodNs']
 assert minimum['bundle-setup']>prep['conservativePeriodNs']
 result={'state':'passed-fitted-audio-contract-comparison-not-adopted','archiveSHA256':sha(ROOT/'build/native-joint-r2-audio-contract-evidence.tar.gz'),'inputCount':len(inputs),'reportCount':len(status['reportSHA256']),'minimumMarginsNs':minimum,'corners':corners,'effectiveCommands':counts,'payloadPhysicalPaths':rows,'maxPayloadDataDelayNs':maxdata,'minimumProtocolCaptureAgeNs':5*prep['conservativePeriodNs'],'clockAwareBoundNs':prep['clockAwareMaxNs'],'qualification':'Fitted exact audio scope under source-bound handshake/intentionalasync-clear comparison. Payload hold is protocol exclusion, not measured positive hold. One protocol period remains between chosen4T clock-aware bound and earliest5T capture; actualpayload data <30ns/worstclock-awareSlack299.551ns. Stage/D/downstreamfunctional timing remains ordinary. No productionSDCchange, wholecore/MTBF/device/electricalIO qualification or assembly/deploy.','reviewerSHA256':sha(Path(__file__))}
 (ROOT/'research/companion/diagnostic-target/native-joint-r2-audio-physical-contract-review.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'state':result['state'],'minimum':minimum,'payloadMaxDataNs':maxdata,'clockAwareMaxNs':prep['clockAwareMaxNs']},indent=2))
if __name__=='__main__':main()
