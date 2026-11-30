#!/usr/bin/env python3
"""Verify retrieved OSD map evidence; do not infer fitted timing closure."""
import argparse,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--raw',type=Path,default=ROOT/'build/osd-map-retrieved')
 a=parser.parse_args();raw=a.raw
 evidence=ROOT/'research/companion/supervisor-osd-port'
 prep=json.loads((evidence/'preparation.json').read_text());candidate=Path(prep['candidate'])
 verification=json.loads((raw/'build/osd-map-verification.json').read_text())
 for n,h in verification['reportSHA256'].items():assert sha(raw/n)==h,n
 assert len(verification['inputSHA256'])==204
 for n,h in verification['inputSHA256'].items():
  if n!='src/fpga/ap_core.qsf':assert sha(candidate/n)==h,n
 old=(candidate/'src/fpga/ap_core.qsf').read_text().splitlines()
 new=(raw/'src/fpga/ap_core.qsf').read_text().splitlines()
 assert len(old)==len(new)
 differences=[(x,y) for x,y in zip(old,new) if x!=y]
 assert len(differences)<=1 and all('LAST_QUARTUS_VERSION' in x and 'LAST_QUARTUS_VERSION' in y for x,y in differences)
 summary=(raw/'src/fpga/output_files/ap_core.map.summary').read_text()
 resources={}
 for label in ('Total registers','Total block memory bits','Total DSP Blocks','Total PLLs'):
  resources[label]=int(re.search(re.escape(label)+r'\s*:\s*([\d,]+)',summary)[1].replace(',',''))
 assert resources['Total block memory bits']==1575008 and resources['Total DSP Blocks']==14 and resources['Total PLLs']==2
 report=(raw/'src/fpga/output_files/ap_core.map.rpt').read_text();ram=[]
 for line in report.splitlines():
  f=[x.strip() for x in line.split(';')[1:-1]]
  if len(f)==9 and ('|osdram:osdram|' in f[0] or '|sprom:pico_rom|' in f[0] or re.search(r'\|spram:picoram\[[0-3]\].pico_ram\|',f[0])) and f[2] in ('ROM','Simple Dual Port','True Dual Port'):
   ram.append(dict(zip(('name','type','mode','depthA','widthA','depthB','widthB','bits','initializer'),f)))
 assert len(ram)==6
 osd=next(r for r in ram if '|osdram:osdram|' in r['name'])
 assert (osd['mode'],osd['depthA'],osd['widthA'],osd['depthB'],osd['widthB'],osd['bits'],osd['initializer'])==('True Dual Port','4096','8','32768','1','32768','keyboard.mif')
 for r in ram:
  if r==osd:continue
  rom='|sprom:pico_rom|' in r['name']
  assert (r['depthA'],r['widthA'],r['bits'])==('8192','32' if rom else '8','262144' if rom else '65536')
  if rom:assert r['type']=='M10K block' and r['initializer']!='None'
 coverage={}
 for line in (raw/'build/timing-audit-post-map/coverage.rpt').read_text().splitlines():
  f=[x.strip() for x in line.split(';')[1:-1]]
  if len(f)==2 and f[1].isdigit():coverage[f[0]]=int(f[1])
 for name in ('no_clock','multiple_clock','generated_clock'):assert coverage[name]==0
 timing={}
 for p in (raw/'build/timing-audit-post-map').glob('*.rpt'):
  m=re.search(r'Worst case slack is ([+-]?\d+\.\d+)',p.read_text())
  if m:timing[p.stem]=float(m[1])
 clocks=[]
 for line in (raw/'build/timing-audit-post-map/clocks.rpt').read_text().splitlines():
  f=[x.strip() for x in line.split(';')[1:-1]]
  if len(f)>=17 and 'general[' in f[0] and f[0].startswith('ic|mp1|') and f[0].endswith('~PLL_OUTPUT_COUNTER|divclk'):
   clocks.append({'name':f[0],'periodNs':float(f[2]),'riseNs':float(f[4]),'fallNs':float(f[5])})
 assert len(clocks)==3
 for c in clocks:
  i=int(re.search(r'general\[(\d)\]',c['name'])[1]);assert abs(c['periodNs']-[1000/112,1000/56,1000/7][i])<.02
  assert c['riseNs']==0 and abs(c['fallNs']-c['periodNs']/2)<.002
 result={'state':'mapped-evidence-verified','root':verification['root'],'flow':json.loads((raw/'build/quartus/candidate-flow-status.json').read_text()),'reportCount':len(verification['reportSHA256']),'reportSHA256':verification['reportSHA256'],'inputCount':204,'inputSHA256':verification['inputSHA256'],'qsfMetadataChanges':differences,'resources':resources,'registerDeltaFromPLLCandidate':resources['Total registers']-15049,'memoryRows':ram,'PLLClocks':clocks,'coverage':coverage,'postMapWorstSlackNs':timing,'qualification':'Unplaced default-corner estimates only. Mixed-width inference retained; physical RAM packing, every-consumer clock ownership, strict/four-corner/fitted timing and external I/O/device gates remain. No new exception.'}
 (evidence/'map-review.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:result[k] for k in ('resources','reportCount','registerDeltaFromPLLCandidate','PLLClocks','coverage')},indent=2))
if __name__=='__main__':main()
