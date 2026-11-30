#!/usr/bin/env python3
"""Source-bound exact-scope physical audio STA comparison; no SDC adoption."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 raw=ROOT/'build/native-joint-r2-physical-retrieved';ev=ROOT/'research/companion/diagnostic-target'
 status=json.loads((raw/'physical-audit-worker/status.json').read_text());assert status['state']=='completed'
 for n,h in status['reportSHA256'].items():assert sha(raw/n)==h,n
 inputs=json.loads((raw/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
 prior=ROOT/'build/native-audio-r2-contract-a3-retrieved'
 for n in inputs:
  if any(k in n for k in ['audio','sound_i2s','sync_fifo','reset_release','cdc_mailbox']):assert sha(raw/n)==sha(prior/n),n
 age=json.loads((ev/'audio-native-mailbox-a2-age-test-results.json').read_text());assert age['state']=='passed'
 vendor=json.loads((ev/'audio-vendor-reset-results.json').read_text());assert vendor['state']=='passed-vendor-two-stage-clear-phase-proof'
 for proof in [age,vendor]:
  for n,h in proof['sourceSHA256'].items():
   if n.startswith('src/'):assert inputs[n]==h,n
 clocks={}
 for line in (raw/'fitted-map-clock-review/register-clock-sources.txt').read_text().splitlines():
  if line.startswith('REGISTER_CLOCK '):
   _,n,c=line.split(maxsplit=2);clocks[n.strip('{}')]=c.strip('{}')
 scope='core_top:ic|audio_mixer:audio_mixer|audio_control_cdc:control_crossing|cdc_mailbox:settings'
 groups={k:sorted(n for n in clocks if n.startswith(scope+'|'+k+'[')) for k in ['held_data','dst_data','request_sync','acknowledge_sync','settle']}
 assert {k:len(v) for k,v in groups.items()}=={'held_data':7,'dst_data':7,'request_sync':3,'acknowledge_sync':3,'settle':2}
 src={clocks[n] for n in groups['held_data']};dst={clocks[n] for n in groups['dst_data']};assert len(src)==len(dst)==1 and src!=dst
 dst=dst.pop();src=src.pop()
 periods={}
 for line in (raw/'fitted-map-audit/clocks.rpt').read_text().splitlines():
  c=[x.strip() for x in line.split(';')[1:-1]]
  if len(c)>3:
   try:periods[c[0]]=float(c[2])
   except ValueError:pass
 assert 81<periods[dst]<82 and 71<periods[src]<72
 # Subtract1ps to be conservative with the report's0.001ns rounding.
 period=min(periods[dst]-.001,1000/12.288);bound=4*period
 pll=(raw/'fitted-pll-atom-review/parameters.txt').read_text();assert 'TIME_OUTPUT_CLOCK_FREQUENCY {12.288 MHz}' in pll
 resets=sorted(n for n in clocks if '|audio_mixer:audio_mixer|' in n and '|reset_release:' in n and '|release_pipe[' in n);assert len(resets)==18
 clears=sorted(n for n in clocks if '|audio_mixer:audio_mixer|' in n and (':rdaclr|' in n or ':wraclr|' in n));assert len(clears)==4
 script=(prior/'audit-native-audio-contract-a3.tcl').read_text()
 # All preserved exact physical register and pin expectations remain checked by Tcl.
 expected=re.findall(r'\{(core_top:[^{}]+)\}',script)
 assert expected and all(n in clocks for n in expected)
 script=script.replace('create_timing_netlist -post_map','create_timing_netlist').replace('audio-contract-review-a3','audio-physical-contract-review').replace('325.436',f'{bound:.3f}')
 script=script.replace('set_false_path -from $request', '# Exact first-stage arrivals only; all later stages retain ordinary timing.\nset_false_path -from $request',1)
 out=ROOT/'build/native-joint-r2-audio-contract-tools';out.mkdir(exist_ok=False)
 (out/'audit-native-audio-contract.tcl').write_text(script)
 prep={'state':'prepared-physical-read-only-comparison-not-adopted','scriptSHA256':sha(out/'audit-native-audio-contract.tcl'),'sourceManifestSHA256':sha(raw/'build/quartus-input-manifest.json'),'sourceClock':src,'destinationClock':dst,'reportedDestinationPeriodNs':periods[dst],'conservativePeriodNs':period,'clockAwareMaxNs':bound,'localResetRegisters':resets,'vendorClearRegisters':clears,'groups':groups,'vendorModelSHA256':vendor['vendorModelSHA256'],'proofSHA256':{n:sha(ev/n) for n in ['audio-native-mailbox-a2-age-test-results.json','audio-vendor-reset-results.json']},'limits':'Exact fitted in-memory comparison only. No SDC export or blanket clock/CPU exception. Must review actual clock-aware bundle delay and one-cycle capture reserve, synchronizer/D/downstream reset timing and ordinary audio FIFO hold. Not MTBF/device/all-reset-phase acceptance.'}
 (out/'audio-physical-contract-preparation.json').write_text(json.dumps(prep,indent=2)+'\n');(ev/'native-joint-r2-audio-contract-preparation.json').write_text(json.dumps(prep,indent=2)+'\n')
 print(json.dumps({'state':prep['state'],'clockAwareMaxNs':bound,'payloadBits':7,'localClearPins':18,'vendorClearPins':4},indent=2))
if __name__=='__main__':main()
