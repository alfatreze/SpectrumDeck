#!/usr/bin/env python3
"""Physical mailbox endpoint/clock inventory only; no exception generation."""
import re,json,hashlib
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 r=ROOT/'build/native-joint-r2-physical-retrieved';file=r/'fitted-map-clock-review/register-clock-sources.txt';clocks={}
 for l in file.read_text().splitlines():
  if l.startswith('REGISTER_CLOCK '):
   _,n,c=l.split(maxsplit=2);clocks[n.strip('{}')]=c.strip('{}')
 groups=defaultdict(lambda:defaultdict(list))
 for n,c in clocks.items():
  if '|cdc_mailbox:' not in n:continue
  scope,leaf=n.rsplit('|',1)
  m=re.fullmatch(r'(held_data|dst_data|request_sync|acknowledge_sync|settle)\[(\d+)\](~DUPLICATE\d*)?',leaf)
  scalar=re.fullmatch(r'(request_toggle|acknowledge_toggle)(~DUPLICATE\d*)?',leaf)
  if m:groups[scope][m[1]].append({'physical':n,'bit':int(m[2]),'clock':c})
  elif scalar:groups[scope][scalar[1]].append({'physical':n,'bit':None,'clock':c})
  else:assert not any(leaf.startswith(x) for x in ['held_data','dst_data','request_sync','acknowledge_sync','settle','request_toggle','acknowledge_toggle']),n
 assert len(groups)==10
 result=[]
 for scope,g in groups.items():
  bits={x['bit'] for x in g['held_data']};assert bits=={x['bit'] for x in g['dst_data']}
  for kind in ['request_sync','acknowledge_sync']:assert {x['bit'] for x in g[kind]}=={0,1,2}
  assert {x['bit'] for x in g['settle']}=={0,1}
  src={x['clock'] for x in g['held_data']};dst={x['clock'] for x in g['dst_data']};assert len(src)==len(dst)==1
  src=src.pop();dst=dst.pop()
  for kind in ['request_toggle','acknowledge_sync']:assert g[kind] and all(x['clock']==src for x in g[kind])
  for kind in ['acknowledge_toggle','request_sync','settle']:assert g[kind] and all(x['clock']==dst for x in g[kind])
  result.append({'scope':scope,'canonicalPayloadBits':sorted(bits),'physicalSourceBits':len(g['held_data']),'physicalCaptureBits':len(g['dst_data']),'sourceClock':src,'destinationClock':dst,'sameClock':src==dst,'endpoints':dict(g),'classification':'keep-ordinary-same-clock' if src==dst else ('audio-comparison-reviewed-separately' if scope.endswith('cdc_mailbox:settings') else 'different-clock-protocol-and-reset-binding-review-pending')})
 assert sum(x['sameClock'] for x in result)==1
 out={'state':'physical-mailbox-inventory-verified-not-constraint-acceptance','mailboxCount':10,'sameClockCount':1,'differentClockCount':9,'groups':result,'clockReportSHA256':sha(file),'mailboxRTL_SHA256':sha(r/'src/fpga/core/cdc_mailbox.sv'),'sourceManifestSHA256':sha(r/'build/quartus-input-manifest.json'),'limits':'Different clock names do not prove physical asynchrony. No clock groups/exceptions generated. Canonical bit completeness and exact~DUPLICATE replicas/clocks checked. Eight nonaudio different-clock instances still require exact source/reset binding, protocol/physical setup/hold/downstream/reset comparison; synchronous APFcommand mailbox ordinary.'}
 (ROOT/'research/companion/diagnostic-target/native-joint-r2-physical-mailbox-inventory.json').write_text(json.dumps(out,indent=2)+'\n')
 print({k:v for k,v in out.items() if k not in ['groups']})
if __name__=='__main__':main()
