#!/usr/bin/env python3
"""Prepare an immutable map-only combinational CPU displacement experiment."""
from pathlib import Path
import hashlib,json,shutil,tarfile,tempfile
from prepare_t80_displacement import transform
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 e=ROOT/'research/companion/wz-pc-hybrid';record=e/'preparation.json'
 if record.exists():raise RuntimeError('Preserve existing displacement candidate')
 proof=json.loads((e/'functional-review.json').read_text())
 if proof['state']!='passed-defined-input-arithmetic-and-cpu-goldens':raise RuntimeError('Missing arithmetic/CPU evidence')
 base=Path(json.loads((ROOT/'research/companion/psg-read-return/preparation.json').read_text())['candidate'])
 m=json.loads((base/'build/quartus-input-manifest.json').read_text());before=m['sourceSHA256']
 assert len(before)==204 and all(sha(base/n)==h for n,h in before.items())
 assert all(before[n]==h for n,h in proof['sourceSHA256'].items())
 candidate=Path(tempfile.mkdtemp(prefix='spectrumdeck-wz-pc-hybrid-',dir=ROOT/'build'))
 for n in before:
  p=candidate/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(base/n,p)
 name='src/fpga/core/T80/T80.vhd'
 tested=ROOT/'build/hybrid-proof-retrieved/ports/sources/T80_wz_adder.vhd'
 assert sha(tested)==proof['cases']['ports']['generatedSHA256']['T80_wz_adder.vhd']
 generated=transform((base/name).read_text(),nibble_carry=True,pc_low9=True);assert generated==tested.read_text()
 (candidate/name).write_text(generated.replace('T80_wz_adder','T80'))
 after={n:sha(candidate/n) for n in before};changed=[n for n,h in before.items() if after[n]!=h];assert changed==[name]
 m['sourceSHA256']=after;m['candidateChanges'].append('Two WZ signed displacement sums use nibble carry select, PC preserves the prior low9 helper and independent upper-byte +/-1 selection; no added sequential stage or assignment-priority/clock/constraint change')
 p=candidate/'build/quartus-input-manifest.json';p.write_text(json.dumps(m,indent=2)+'\n')
 archive=ROOT/'build/wz-pc-hybrid-input.tar.gz'
 if archive.exists():raise RuntimeError('Preserve transfer archive')
 with tarfile.open(archive,'w:gz') as t:
  for n in after:t.add(candidate/n,arcname=n)
  t.add(p,arcname='build/quartus-input-manifest.json')
 r={'state':'prepared-map-only','candidate':str(candidate),'inputCount':204,'sourceSHA256':after,'changedInputs':changed,'archive':str(archive),'archiveSHA256':sha(archive),'functionalReviewSHA256':sha(e/'functional-review.json'),'qualification':'Defined-binary combinational equivalence, inherited CPU licenses retained. Shared main/GS CPU arithmetic changes without clock/reset/enable/priority changes. Map-only diagnostic, not timing or hardware closure.'}
 record.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:r[k] for k in ('candidate','changedInputs','archiveSHA256')}))
if __name__=='__main__':main()
