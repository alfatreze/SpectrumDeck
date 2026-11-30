#!/usr/bin/env python3
"""Freeze one CPU arithmetic delta over audio-r2, for strict map only."""
import hashlib,json,re,shutil,tarfile,tempfile
from pathlib import Path
from prepare_t80_block_io import transform
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target'
 parent=json.loads((ev/'native-audio-r2-preparation.json').read_text());base=Path(parent['candidate']);old=parent['sourceSHA256']
 assert len(old)==224
 for n,h in old.items():assert sha(base/n)==h,n
 proof=json.loads((ev/'t80-block-io-results.json').read_text());assert proof['state']=='passed-binary-arithmetic-and-finite-paired-CPU'
 assert proof['transformSHA256']==sha(ROOT/'tools/prepare_t80_block_io.py')
 target='src/fpga/core/T80/T80.vhd';pure=transform((base/target).read_text())
 for profile in ['instruction','ports','interrupt']:
  case=proof['cases'][profile];assert case['state']=='passed'
  for n,h in case['baselineSHA256'].items():assert sha(base/'src/fpga/core/T80'/n)==h,n
  assert hashlib.sha256(re.sub(r'\bT80\b','T80_block_io',pure).encode()).hexdigest()==case['generatedSHA256']['T80_block_io.vhd']
 out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-cpu-block-io-r1-',dir=ROOT/'build'))
 for n in old:
  p=out/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,p)
 (out/target).write_text(pure)
 after={n:sha(out/n) for n in old};assert [n for n in old if after[n]!=old[n]]==[target]
 manifest=json.loads((base/'build/quartus-input-manifest.json').read_text());manifest['sourceSHA256']=after
 manifest['candidateChanges'].append('CPU block IO sum reassociation only; no added sequential state, other ID16 consumers unchanged, strict inherited SDC')
 (out/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 audit=ROOT/'build/native-audio-r1-audit-tools'
 for n in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_native_fullcore_pad.tcl']:
  shutil.copy2(audit/n,out/n)
 archive=out.with_suffix('.tar.gz')
 with tarfile.open(archive,'w:gz') as t:
  for n in after:t.add(out/n,arcname=n)
  for n in ['build/quartus-input-manifest.json','audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_native_fullcore_pad.tcl']:t.add(out/n,arcname=n)
 result={'state':'prepared-strict-map-only','candidate':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'inputCount':len(after),'sourceSHA256':after,'sourceManifestSHA256':sha(out/'build/quartus-input-manifest.json'),'changedInputs':[target],'proofSHA256':sha(ev/'t80-block-io-results.json'),'parentPreparationSHA256':sha(ev/'native-audio-r2-preparation.json'),'toolSHA256':sha(Path(__file__)),'limits':'Experimental CPU arithmetic delta; defined binary/finite tests only. Whole-cone and combined consumer/resource/clock review required. No new constraints, fit, assembly or deploy.'}
 (ev/'native-cpu-block-io-r1-preparation.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:result[k] for k in ['candidate','archive','archiveSHA256','inputCount']},indent=2))
if __name__=='__main__':main()
