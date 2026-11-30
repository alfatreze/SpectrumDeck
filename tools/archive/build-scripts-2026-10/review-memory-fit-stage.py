from pathlib import Path
import re,json,hashlib
out=Path('research/companion/memory32k/completed-fit-stage');v=json.loads((out/'build/fit-stage-verification.json').read_text())
for n,h in v['reportSHA256'].items():assert hashlib.sha256((out/n).read_bytes()).hexdigest()==h,n
fit=(out/'src/fpga/output_files/ap_core.fit.rpt').read_text(encoding='latin-1')
header=None;rows=[]
for line in fit.splitlines():
 f=[x.strip() for x in line.split(';')[1:-1]]
 if f and f[0]=='Name' and 'M10K blocks' in f:header=f
 elif header and len(f)==len(header) and ('|spram:picoram[' in f[0] or '|sprom:pico_rom|' in f[0]):
  d=dict(zip(header,f)); rows.append({k:d[k] for k in ('Name','Type','Mode','Port A Depth','Port A Width','M10K blocks','MLABs','Implementation Bits','MIF')})
assert len(rows)==5,len(rows)
assert sorted(int(r['M10K blocks']) for r in rows)==[8,8,8,8,32]
assert all(r['Port A Depth']=='8192' and r['MLABs']=='0' for r in rows)
sta=(out/'src/fpga/output_files/ap_core.sta.summary').read_text();groups={}
for typ,slack in re.findall(r'Type\s*:\s*(.*?)\nSlack\s*:\s*([-\d.]+)',sta):
 m=re.match(r'(Slow|Fast) 1100mV (0C|85C) Model (Setup|Hold|Recovery|Removal|Minimum Pulse Width)',typ)
 if m:
  key=' '.join(m.groups());groups[key]=min(groups.get(key,float('inf')),float(slack))
assert len(groups)==20,len(groups)
record={'scope':'Completed fit and standard STA only; detailed baseline/strict audits still active. No timing closure or hardware qualification.','candidateRoot':v['root'],'inputCount':len(v['inputSHA256']),'fittedVectorVerified':True,'inputSHA256':v['inputSHA256'],'reportSHA256':v['reportSHA256'],'supervisorMemoryRows':rows,'supervisorPhysicalM10KBlocks':64,'standardTimingWorstSlackNs':groups,'resources':{'ALMs':14173,'ALMCapacity':18480,'registers':15996,'blockMemoryBits':1575008,'RAMBlocks':202,'RAMBlockCapacity':308,'DSPs':14,'PLLs':2},'fitElapsed':'03:13:03','qualificationGatesOpen':['Negative standard setup slack','Detailed baseline/strict endpoint review','I/O coverage and physical memory budgets','Stack and actual companion call paths','Guest isolation and Pocket tests']}
Path('research/companion/memory32k/fit-stage-review.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'supervisorM10KBlocks':64,'standardTiming':groups},indent=2))
