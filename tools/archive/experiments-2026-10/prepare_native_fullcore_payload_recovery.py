#!/usr/bin/env python3
"""Freeze A2 from immutable A1, changing only its stale payload counter source."""
import hashlib,json,shutil,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';prior_path=ROOT/'build/native-fullcore-a1-preserved/native-fullcore-preparation.json';prior=json.loads(prior_path.read_text());base=Path(prior['candidate'])
 old=prior['sourceSHA256'];assert all(sha(base/n)==h for n,h in old.items())
 proof=json.loads((ev/'native-companion-island-results.json').read_text());assert proof['state']=='passed'
 for n,h in proof['sourceSHA256'].items():assert sha(ROOT/n)==h,n
 expected=json.loads((ev/'signaltap-v13-preparation-a2.json').read_text())['inputSHA256']['core/companion_payload_buffer.sv'];relative='src/fpga/core/companion_payload_buffer.sv'
 assert sha(ROOT/relative)==expected
 out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-fullcore-a2-',dir=ROOT/'build'))
 for n in old:
  p=out/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,p)
 shutil.copy2(ROOT/relative,out/relative)
 after={n:sha(out/n) for n in old};assert [n for n in old if old[n]!=after[n]]==[relative]
 assert sha(Path(proof['build'])/'probe.hex')==after['src/firmware/firmware.hex']
 manifest=json.loads((base/'build/quartus-input-manifest.json').read_text());manifest['sourceSHA256']=after;manifest['candidateChanges'].append('A2 restores exact balanced payload counter from qualified V13; no state/capture/interface change')
 (out/'build').mkdir(exist_ok=True);(out/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 archive=ROOT/'build/native-fullcore-a2-inputs.tar.gz';assert not archive.exists()
 with tarfile.open(archive,'w:gz') as t:
  for n in after:t.add(out/n,arcname=n)
  t.add(out/'build/quartus-input-manifest.json',arcname='build/quartus-input-manifest.json')
 report={**prior,'state':'prepared-for-map-not-fit','revision':'a2-balanced-payload','candidate':str(out),'sourceSHA256':after,'archive':str(archive),'archiveSHA256':sha(archive),'CPUProofSHA256':sha(ev/'native-companion-island-results.json'),'toolSHA256':sha(Path(__file__)),'parentPreparationSHA256':sha(prior_path),'parentCandidate':str(base),'changedParentInputs':[relative],'reason':'A1 export copied old linear payload function; map152.061ns data path/slack-138.858 rejected before fit. Exact V13 qualified compact counter restored; all other223-input profile bindings retained.'}
 assert all(sha(base/n)==h for n,h in old.items())
 (ev/'native-fullcore-preparation-a1.json').write_bytes(prior_path.read_bytes())
 (ev/'native-fullcore-preparation-a2.json').write_text(json.dumps(report,indent=2)+'\n')
 (ev/'native-fullcore-preparation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'candidate':str(out),'archiveSHA256':report['archiveSHA256']},indent=2))
if __name__=='__main__':main()
