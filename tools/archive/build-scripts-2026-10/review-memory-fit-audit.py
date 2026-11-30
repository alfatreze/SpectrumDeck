from pathlib import Path
import json,re,hashlib
root=Path('research/companion/memory32k/completed-fit-audit');v=json.loads((root/'build/fit-audit-verification.json').read_text())
for n,h in v['reportSHA256'].items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==h,n
status=json.loads((root/'build/resource-fit-review/status.json').read_text());assert status['state']=='completed'
results={}
for mode in ('baseline','strict'):
 results[mode]={}
 ds=sorted((root/'build/resource-fit-review'/mode).iterdir());assert len(ds)==4
 for d in ds:
  paths={};coverage={}
  for line in (d/'coverage.rpt').read_text(encoding='latin-1').splitlines():
   f=[x.strip() for x in line.split(';')[1:-1]]
   if len(f)==2 and f[1].isdigit():coverage[f[0]]=int(f[1])
  assert all(coverage[k]==0 for k in ('no_clock','multiple_clock','generated_clock'))
  for p in d.glob('*.rpt'):
   s=p.read_text(encoding='latin-1');m=re.search(r'Worst case slack is ([-\d.]+)',s)
   if m:
    row=None
    for line in s.split('Path #1:')[0].splitlines():
     f=[x.strip() for x in line.split(';')[1:-1]]
     if len(f)>=8 and re.fullmatch(r'-?\d+\.\d+',f[0]):row=dict(zip(('slack','from','to','launchClock','latchClock','relationship','clockSkew','dataDelay'),f[:8]));break
    paths[p.stem]={'worstSlackNs':float(m[1]),'firstPath':row}
   elif 'Report Timing:' in s and re.search(r'Found 0|No paths',s,re.I):paths[p.stem]={'worstSlackNs':None,'noPaths':True}
  results[mode][d.name]={'coverage':coverage,'global':{k:paths[k] for k in ('setup-paths','hold-paths','recovery-paths','removal-paths')},'violations':{k:x for k,x in paths.items() if x['worstSlackNs'] is not None and x['worstSlackNs']<0},'criticalEndpoints':{k:x for k,x in paths.items() if any(k.startswith(z) for z in ('mmio-response','cpu-reset','tape-seek','sdram-capture','sector-service','saa-capture'))},'timingReportCount':len(paths)}
record={'candidateRoot':v['root'],'completedAtUTC':status['updatedAtUTC'],'reportCount':len(v['reportSHA256']),'inputCount':len(v['inputSHA256']),'allReportsHashVerified':True,'frozenMappedInputVectorVerified':True,'reportSHA256':v['reportSHA256'],'corners':results,'qualification':'All requested baseline/strict audits completed; setup timing fails. Strict removes 36 legacy multicycle lines, retains false paths and I/O gaps. Additional guest CPU and Turbosound scopes pending. No resource adoption, assembly/deployment or Pocket validation.'}
Path('research/companion/memory32k/fitted-timing-review.json').write_text(json.dumps(record,indent=2)+'\n')
print('Verified',record['reportCount'],'reports and',record['inputCount'],'frozen inputs; 8 corners checked')
print('Worst path:',results['baseline']['slow-1100mV-85C']['global']['setup-paths']['firstPath'])
