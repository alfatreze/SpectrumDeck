#!/usr/bin/env python3
"""Require all cold/lock/fault state and lifecycle clocks in the V8 map."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 root=ROOT/'build/diagnostic-map-v8-retrieved';review=ROOT/'research/companion/diagnostic-target/map-review-v8.json'
 mapped=json.loads(review.read_text());assert mapped['flow']['state']=='completed'
 assert mapped['coverage']['no_clock']==mapped['coverage']['multiple_clock']==0
 for n,h in mapped['flow']['reportSHA256'].items():assert sha(root/n)==h,n
 expected=json.loads((root/'inputs.json').read_text())
 for n,h in expected.items():assert sha(root/'project'/n)==h,n
 status=json.loads((root/'clock-review/status.json').read_text());assert status['state']=='completed'
 for n,h in status['reportSHA256'].items():assert sha(root/n)==h,n
 clocks={}
 for line in (root/'clock-review/register-clock-sources.txt').read_text().splitlines():
  m=re.fullmatch(r'REGISTER_CLOCK (.*?) (.*)',line)
  if m:clocks[m[1].strip('{}')]=m[2].strip('{}')
 prefix='companion_diagnostic_core_top:ic|companion_diagnostic_startup:startup|'
 names=['cold_ready','startup_complete','clock_fault']+[f'cold_count[{i}]' for i in range(16)]+[f'stable_count[{i}]' for i in range(4)]+[f'{kind}_lock_sync[{i}]' for kind in ['supervisor','pixel'] for i in range(3)]
 assert len(names)==29
 actual={n.removeprefix(prefix):c for n,c in clocks.items() if n.startswith(prefix)}
 assert set(actual)==set(names),(set(names)-set(actual),set(actual)-set(names))
 assert set(actual.values())=={'clk_74a'},actual
 lifecycle='companion_diagnostic_core_top:ic|companion_diagnostic_supervisor:island|companion_diagnostic_lifecycle:managed_lifetime.lifecycle|cdc_mailbox:commands|held_data[0]'
 assert clocks[lifecycle]=='clk_74a',clocks.get(lifecycle)
 source=ROOT/'src/fpga/diagnostic/companion_diagnostic_startup.sv';assert sha(source)==expected['diagnostic/companion_diagnostic_startup.sv']
 baseline=json.loads((ROOT/'research/companion/diagnostic-target/map-review-v6.json').read_text())
 for k in ['Total block memory bits','Total DSP Blocks','Total PLLs']:assert mapped['resources'][k]==baseline['resources'][k],k
 assert len(mapped['memoryRows'])==len(baseline['memoryRows'])==9
 record={'state':'all29-startup-registers-and-lifecycle-source-clock-qualified-in-map','startupRegisterClocks':actual,'lifecycleHeldDataClock':clocks[lifecycle],
 'registerDeltaFromV6':mapped['resources']['Total registers']-baseline['resources']['Total registers'],
 'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [source,Path(__file__)]},'mapEvidenceSHA256':sha(review),'clockReviewStatusSHA256':sha(root/'clock-review/status.json'),
 'limits':'Mapped clock connectivity and state retention only. No netlist behavioral equivalence, physical power-up/reset/PLL phase/CDC/routing/packing/I/O/device claim. V7 failure retained; exact compiler optimization root cause unproven.'}
 (ROOT/'research/companion/diagnostic-target/startup-map-retention-results.json').write_text(json.dumps(record,indent=2)+'\n');print('All29startup registers and lifecycle held_data clocked by clk_74a; memory/DSP/PLL unchanged; register delta',record['registerDeltaFromV6'])
if __name__=='__main__':main()
