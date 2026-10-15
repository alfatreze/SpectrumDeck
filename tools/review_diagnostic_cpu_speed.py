#!/usr/bin/env python3
"""Compare identical firmware at two modeled supervisor rates; no fit claim."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target';rows=[]
 for mhz in (7,14):
  ep=evidence/f'incremental-budget-{mhz}mhz-results.json';r=json.loads(ep.read_text());raw=ROOT/f'build/diagnostic-incremental-budget-{mhz}mhz'
  for n,h in r['sourceSHA256'].items():assert sha(ROOT/n)==h,n
  for n,h in r['generatedSHA256'].items():assert sha(raw/n)==h,n
  assert r['measurements']['commands']==211 and r['maximumStepEntryState']==r['maximumStepExitState']==1
  rows.append({'nominalMHz':mhz,'maximumObservedCycles':r['measurements']['maximumWholeStepCycles'],'millisecondsOnlyAtNominalClock':r['measurements']['maximumWholeStepCycles']/(mhz*1000),'romBytes':r['romBytes'],'globalBytes':r['globalBytes'],'observedStackBytes':r['measurements']['observedStackBytes'],'evidenceSHA256':sha(ep)})
 a=ROOT/'build/diagnostic-incremental-budget-7mhz';b=ROOT/'build/diagnostic-incremental-budget-14mhz'
 assert sha(a/'probe.bin')==sha(b/'probe.bin')
 assert (a/'fixture-at-run.sv').read_text()==(b/'fixture-at-run.sv').read_text().replace('always #35.714 pico=~pico;','always #71 pico=~pico;').replace('.CLOCK_HZ(14000000)','.CLOCK_HZ(7000000)')
 result={'state':'identical-firmware-passes-7-and-14MHz-digital-workloads','profiles':rows,'firmwareBinarySHA256':sha(a/'probe.bin'),'reviewToolSHA256':sha(Path(__file__)),'limits':'Ideal CPU periods142ns/71.428ns, not exact physical7/14MHz. Two-state emulated-host profile only. PLL/wrappers/config frozen at7MHz. Faster CPU needs new vendorPLL output/timebase configuration and full clock/RAM/CDC/constraint/map/physical review; no frequency/timing/power/device guarantee.'}
 (evidence/'cpu-speed-comparison-results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
