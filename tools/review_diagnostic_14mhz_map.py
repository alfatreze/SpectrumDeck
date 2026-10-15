#!/usr/bin/env python3
"""Qualify V12 mapped clock delta, retained startup and strict CPU estimates."""
import hashlib,json,re
from collections import Counter
from pathlib import Path
from review_diagnostic_pad_powerup_map import clock_map
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def slacks(path):
 values=[float(x) for x in re.findall(r'Slack\s*;\s*([+-]?\d+\.\d+)',path.read_text())];assert values,path
 return min(values)
def main():
 raw=ROOT/'build/diagnostic-map-v12-retrieved';base=ROOT/'build/diagnostic-map-v11-retrieved';evidence=ROOT/'research/companion/diagnostic-target'
 for name in ('pipeline-status.json','supplement-status.json'):assert json.loads((raw/name).read_text())['state']=='completed'
 for name in ('analysis/status.json','clock-review/status.json'):
  r=json.loads((raw/name).read_text());assert r['state']=='completed'
  for n,h in r['reportSHA256'].items():assert sha(raw/n)==h,n
 for n,h in json.loads((raw/'inputs.json').read_text()).items():assert sha(raw/'project'/n)==h,n
 prior=json.loads((evidence/'map-review-v11.json').read_text());current=json.loads((evidence/'map-review-v12.json').read_text())
 assert current['coverage']==prior['coverage']
 for n in ('Total block memory bits','Total DSP Blocks','Total PLLs'):assert current['resources'][n]==prior['resources'][n],n
 assert current['memoryRows']==prior['memoryRows']
 old=clock_map(base/'clock-review/register-clock-sources.txt');new=clock_map(raw/'clock-review/register-clock-sources.txt')
 for n in old.keys()&new.keys():assert old[n]==new[n],n
 added=sorted(new.keys()-old.keys());removed=sorted(old.keys()-new.keys())
 assert len(added)==1 and added[0].endswith('companion_millisecond_clock:timebase|cycles[13]') and not removed,(added,removed)
 assert current['resources']['Total registers']==prior['resources']['Total registers']+1
 cpu='ic|clocks|supervisor|altera_pll_i|general[2].gpll~PLL_OUTPUT_COUNTER|divclk'
 a={r[0]:r for r in prior['clockRows']};b={r[0]:r for r in current['clockRows']};assert a.keys()==b.keys()
 for n in a:
  if n!=cpu:assert a[n]==b[n],n
 assert abs(float(b[cpu][2])*2-float(a[cpu][2]))<=0.002
 assert b[cpu][4]=='0.000' and b[cpu][14]==a[cpu][14]
 text=(raw/'pad-powerup-review/parameters.txt').read_text();blocks=re.split(r'(?=^ATOM )',text,flags=re.M)[1:];assert len(blocks)==86
 for block in blocks:assert 'PARAM BOOL_POWERS_UP 0' in block and 'PARAM BOOL_POWER_UP_DONT_CARE 0' in block
 assert 'Ignored assignment POWER_UP' not in (raw/'analysis/map.log').read_text()
 # Exact RAM-pin identities/ownership match the already reviewed V9 inventory.
 pins=lambda p:{line for line in p.read_text().splitlines() if line.startswith('RAM_CLOCK_PIN ')}
 assert pins(raw/'v12-ram-clocks/ram-pins.txt')==pins(ROOT/'build/diagnostic-map-v9-retrieved/v9-ram-clocks/ram-pins.txt')
 assert len(pins(raw/'v12-ram-clocks/ram-pins.txt'))==320
 result={'state':'qualified-V12-mapped-14MHz-domain-not-physical','resources':current['resources'],'logicalRegisterCount':len(new),'commonClocksUnchanged':len(old.keys()&new.keys()),'addedRegisters':added,'removedRegisters':removed,'supervisorClockBefore':a[cpu],'supervisorClockAfter':b[cpu],'CPU_domain_strictUnplacedNs':{n:slacks(raw/f'cpu-domain/{n}.rpt') for n in ('setup','hold')},'PADStartupLOWFFs':86,'RAMClockPinsUnchanged':320,'coverage':current['coverage'],'mapReviewSHA256':sha(evidence/'map-review-v12.json'),'toolSHA256':sha(Path(__file__)),'limits':'Default-corner unplaced CPU self-domain estimate; not all-corner fitted timing or effective CDC/I/O closure. No timing exception added; SPI/CDC/reset/PLLrealization/externalI/O/packing remain separate. No fit/assembly/device claim.'}
 (evidence/'14mhz-map-comparison-results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
