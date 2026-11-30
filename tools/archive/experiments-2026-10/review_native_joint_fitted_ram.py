#!/usr/bin/env python3
"""Reconcile logical RAMs with routed packing and actual physical clock pins."""
import re,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ram_rows(p,header,width,index):
 t=p.read_text(encoding='latin-1');a=t.index(header);out={}
 for l in t[a:].splitlines():
  c=[v.strip() for v in l.split(';')[1:-1]]
  if len(c)==width and c[index].isdigit():out[c[0]]=c
  elif out and l.startswith(('; Fitter ','; Analysis & Synthesis ')) and header not in l:break
 assert len(out)==29,(str(p),len(out));return out

def pins(p):
 out={}
 for l in p.read_text().splitlines():
  if l.startswith('RAM_CLOCK_PIN '):
   _,n,c=l.split(maxsplit=2);out[n.strip('{}')]=c.strip('{}')
 return out

def short(n):return re.sub(r'(^|\|)[^|:]+:',r'\1',n)
def main():
 m=ROOT/'build/native-joint-r2-retrieved';r=ROOT/'build/native-joint-r2-physical-retrieved'
 mp=ram_rows(m/'src/fpga/output_files/ap_core.map.rpt','; Analysis & Synthesis RAM Summary',9,4)
 fp=ram_rows(r/'physical-audit-worker/fit-at-start/src/fpga/output_files/ap_core.fit.rpt','; Fitter RAM Summary',28,4)
 assert mp.keys()==fp.keys()
 for n,f in fp.items():
  x=mp[n];norm=lambda v:'0' if v=='--' else v
  assert list(map(norm,[f[2],*f[4:8],f[12]]))==list(map(norm,[x[2],*x[3:8]])),n
 assert sum(int(x[18]) for x in fp.values())==171 and sum(int(x[19]) for x in fp.values())==0 and sum(int(x[12]) for x in fp.values())==1314656
 sites=[v.strip() for x in fp.values() for v in x[21].split(',')];assert len(sites)==len(set(sites))==171
 actual=pins(r/'fitted-map-clock-review/ram-pins.txt');logical=pins(m/'map-clock-review/ram-pins.txt');assert len(actual)==296 and len(logical)==926
 assert all(n in logical and logical[n]==c for n,c in actual.items())
 groups={n:{p:c for p,c in actual.items() if p.startswith(short(n).rsplit('|',1)[0]+'|')} for n in fp}
 assert all(groups.values()) and sum(map(len,groups.values()))==296
 gs=next(v for n,v in groups.items() if '|gs:gs|' in n);assert len(gs)==128 and sum(n.endswith('|clk0') for n in gs)==64 and sum(n.endswith('|clk1') for n in gs)==64 and all(c=='ic|mp1|altera_pll_i|general[1].gpll~PLL_OUTPUT_COUNTER|divclk' for c in gs.values())
 d={'state':'passed-fitted-RAM-packing-and-physical-clock-reconciliation','RAMGroups':29,'M10KBlocks':171,'MLABs':0,'memoryBits':1314656,'uniqueM10KSites':sites,'postmapLogicalClockPins':926,'packedPhysicalClockPins':296,'physicalPinsAreSameClockSubsetOfLogical':True,'GSPhysicalRAMClockPins':128,'GSCLK0Pins':64,'GSCLK1Pins':64,'groups':{n:{'shape':f[1:21],'sites':f[21],'clockPins':groups[n]} for n,f in fp.items()},'sourceReportsSHA256':{str(p.relative_to(ROOT)):sha(p) for p in [m/'src/fpga/output_files/ap_core.map.rpt',r/'physical-audit-worker/fit-at-start/src/fpga/output_files/ap_core.fit.rpt',r/'fitted-map-clock-review/ram-pins.txt']},'limits':'Packed physical296 clockpins replace926 logical prepacking pins; all29RAMgroups and clock owners reconciled. No RAM electrical, functional guest/media/device, I/O or wholecore timing acceptance.'}
 (ROOT/'research/companion/diagnostic-target/native-joint-r2-fitted-RAM-review.json').write_text(json.dumps(d,indent=2)+'\n');print({k:v for k,v in d.items() if k not in ['groups','uniqueM10KSites','sourceReportsSHA256']})
if __name__=='__main__':main()
