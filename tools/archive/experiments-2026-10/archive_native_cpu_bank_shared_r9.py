#!/usr/bin/env python3
"""Archive completed joint map/audits and exact generated ROM data; no build."""
import argparse,hashlib,json,re,tarfile
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--archive',type=Path,required=True);a=p.parse_args();r=a.root.resolve()
 inputs=json.loads((r/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
 names=set(inputs)|{'build/quartus-input-manifest.json','launch.json'}
 for n,h in inputs.items():assert sha(r/n)==h,n
 for status in ['stage-map/status.json','map-audit-worker/status.json','map-audit-supplement/status.json']:
  s=json.loads((r/status).read_text());assert s['state']=='completed',s
  for n,h in s['reportSHA256'].items():assert sha(r/n)==h,n
 for folder in ['stage-map','map-audit-worker','map-audit-supplement','map-audit','map-clock-review','map-pad-powerup-review','map-audit-worker-launch-race-preserved','cpu-consumer-review','fdc-consumer-review','src/fpga/output_files']:
  for q in (r/folder).rglob('*'):
   if q.is_file() and q.suffix in ['.json','.rpt','.summary','.txt','.log','.mif']:names.add(str(q.relative_to(r)))
 text=(r/'src/fpga/output_files/ap_core.map.rpt').read_text();rows=[]
 for line in text[text.index('; Analysis & Synthesis RAM Summary'):].splitlines():
  c=[v.strip() for v in line.split(';')[1:-1]]
  if len(c)==9 and c[3].isdigit() and c[4].isdigit() and c[7].isdigit():rows.append(c)
  if rows and line.startswith('; Analysis & Synthesis DSP Block Usage Summary'):break
 assert len(rows)==29
 rom=next(c for c in rows if '|sprom:pico_rom|' in c[0]);mif=(r/'src/fpga'/rom[8]).resolve();assert mif.is_relative_to(r)
 words={int(n):int(v,2) for n,v in re.findall(r'^\s*(\d+)\s*:\s*([01]{32});',mif.read_text(),re.M)}
 expected=[int(v,16) for v in (r/'src/firmware/firmware.hex').read_text().split()]
 assert len(expected)==4096 and set(words)==set(range(4096)) and [words[i] for i in range(4096)]==expected
 for c in rows:
  path=(r/'src/fpga'/c[8]).resolve()
  if path.is_relative_to(r) and path.is_file():names.add(str(path.relative_to(r)))
 review={'all4096WordsMatch':True,'MIFSHA256':sha(mif),'MIFRelativePath':str(mif.relative_to(r))}
 (r/'joint-ROM-review.json').write_text(json.dumps(review,indent=2)+'\n');names.add('joint-ROM-review.json')
 manifest={n:sha(r/n) for n in sorted(names)};(r/'joint-evidence-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 with tarfile.open(a.archive,'w:gz') as t:
  for n in sorted(names):t.add(r/n,arcname=n)
  t.add(r/'joint-evidence-manifest.json',arcname='joint-evidence-manifest.json')
 print(json.dumps({'files':len(names),'archiveSHA256':sha(a.archive),'ROM':review},indent=2))
if __name__=='__main__':main()
