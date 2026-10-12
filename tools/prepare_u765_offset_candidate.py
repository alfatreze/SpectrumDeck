#!/usr/bin/env python3
"""Prepare a frozen map-only offset-predicate candidate after acquisition proof."""
import hashlib,json,re,shutil,tarfile,tempfile
from pathlib import Path
from prepare_u765_offset_predicate import transform
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 e=ROOT/'research/companion/u765-offset-predicate'
 if (e/'preparation.json').exists():raise RuntimeError('Preserve existing candidate')
 proof=json.loads((e/'acquisition-review.json').read_text());assert proof['state']=='passed-acquisition-goldens-with-zero-track-rejection'
 base=Path(json.loads((ROOT/'research/companion/wz-displacement/preparation.json').read_text())['candidate']);m=json.loads((base/'build/quartus-input-manifest.json').read_text());before=m['sourceSHA256'];assert len(before)==204 and all(sha(base/n)==h for n,h in before.items())
 assert all(before[n]==h for n,h in proof['sourceSHA256'].items())
 name='src/fpga/core/u765.sv';prototype=transform((base/name).read_text(),reject_zero_tracks=True);assert hashlib.sha256(prototype.encode()).hexdigest()==proof['prototypeSHA256']
 tested=(ROOT/'build/u765-metadata-validated-media-proof/u765_candidate.sv').read_text();tested=re.sub(r'\bu765_candidate_dpram\b','u765_dpram',tested);tested=re.sub(r'\bu765_candidate\b','u765',tested).replace('begin : fdc_test\n','begin\n');assert tested==prototype
 root=Path(tempfile.mkdtemp(prefix='spectrumdeck-u765-offset-predicate-',dir=ROOT/'build'))
 for n in before:
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(base/n,p)
 (root/name).write_text(prototype);after={n:sha(root/n) for n in before};changed=[n for n,h in before.items() if h!=after[n]];assert changed==[name];m['sourceSHA256']=after;m['candidateChanges'].append('Stored17-bit correlated offset/nonzero tag with same RAM response; rejectzero-trackreadiness, allclocks/reset/CE/priority/constraints/firmware retained.')
 p=root/'build/quartus-input-manifest.json';p.write_text(json.dumps(m,indent=2)+'\n');archive=ROOT/'build/u765-offset-predicate-input.tar.gz';assert not archive.exists()
 with tarfile.open(archive,'w:gz') as t:
  for n in after:t.add(root/n,arcname=n)
  t.add(p,arcname='build/quartus-input-manifest.json')
 x={'state':'prepared-map-only','candidate':str(root),'inputCount':204,'sourceSHA256':after,'changedInputs':changed,'archive':str(archive),'archiveSHA256':sha(archive),'acquisitionReviewSHA256':sha(e/'acquisition-review.json'),'scope':'Map/post-map only; no timing or physical qualification.'};(e/'preparation.json').write_text(json.dumps(x,indent=2)+'\n');print(json.dumps({'candidate':str(root),'archiveSHA256':sha(archive)}))
if __name__=='__main__':main()
