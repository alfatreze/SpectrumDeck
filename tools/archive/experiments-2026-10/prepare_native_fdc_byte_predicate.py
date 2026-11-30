#!/usr/bin/env python3
"""Freeze only the tested FDC count predicate over audio-r2; strict map only."""
import hashlib,json,re,shutil,tarfile,tempfile
from pathlib import Path
from prepare_u765_byte_predicate import transform
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';parent=json.loads((ev/'native-audio-r2-preparation.json').read_text());base=Path(parent['candidate']);old=parent['sourceSHA256'];assert len(old)==224
 for n,h in old.items():assert sha(base/n)==h,n
 seed=json.loads((ev/'u765-byte-predicate-results.json').read_text());assert seed['state']=='passed-isolated-byte-count-predicate-transition-proof'
 proof=json.loads((ev/'u765-byte-predicate-native-results.json').read_text());assert proof['state']=='passed-native-media-read-write-predicate-proof'
 for p in [seed['positive'],proof['positive'],proof['negative']]:assert p['transformSHA256']==sha(ROOT/'tools/prepare_u765_byte_predicate.py')
 target='src/fpga/core/u765.sv';pure=transform((base/target).read_text())
 raw_hash=sha(base/target)
 assert raw_hash in proof['positive']['sourceSHA256'].values() and raw_hash in seed['positive']['sourceSHA256'].values()
 anchor='always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers'
 expected=pure.replace(anchor,anchor.replace('begin\n','begin : fdc_test\n',1))
 expected=re.sub(r'\bu765_dpram\b','u765_byte_predicate_dpram',re.sub(r'\bmodule u765\b','module u765_byte_predicate',expected))
 assert hashlib.sha256(expected.encode()).hexdigest()==proof['positive']['generatedSHA256']['u765_byte_predicate.sv']
 out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-fdc-byte-r1-',dir=ROOT/'build'))
 for n in old:
  p=out/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,p)
 (out/target).write_text(pure)
 after={n:sha(out/n) for n in old};assert [n for n in old if after[n]!=old[n]]==[target]
 manifest=json.loads((base/'build/quartus-input-manifest.json').read_text());manifest['sourceSHA256']=after
 manifest['candidateChanges'].append('FDC maintained byte-count zero predicate at all three writers only; CPU unchanged audio-r2 baseline, inherited strict SDC')
 (out/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 audits=ROOT/'build/native-audio-r1-audit-tools'
 for n in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_native_fullcore_pad.tcl']:shutil.copy2(audits/n,out/n)
 archive=out.with_suffix('.tar.gz')
 with tarfile.open(archive,'w:gz') as t:
  for n in after:t.add(out/n,arcname=n)
  for n in ['build/quartus-input-manifest.json','audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_native_fullcore_pad.tcl']:t.add(out/n,arcname=n)
 result={'state':'prepared-strict-map-only','candidate':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'inputCount':len(after),'sourceSHA256':after,'sourceManifestSHA256':sha(out/'build/quartus-input-manifest.json'),'changedInputs':[target],'proofSHA256':{n:sha(ev/n) for n in ['u765-byte-predicate-results.json','u765-byte-predicate-native-results.json']},'parentPreparationSHA256':sha(ev/'native-audio-r2-preparation.json'),'toolSHA256':sha(Path(__file__)),'limits':'Isolated byte-count predicate only; sector-size/timeout cones unchanged. CPU arithmetic candidate not selected or included. Strict map/resource/clock/consumer review required; no constraints, fit, assembly or deployment.'}
 (ev/'native-fdc-byte-r1-preparation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['candidate','archive','archiveSHA256','inputCount']},indent=2))
if __name__=='__main__':main()
