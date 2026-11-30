#!/usr/bin/env python3
"""Freeze tested CPU routing/terminal and joint FDC control repair over audio-r2."""
import hashlib,json,re,shutil,tarfile,tempfile
from pathlib import Path
from prepare_t80_control_cone import transform as cpu_transform
from prepare_u765_control_cone import transform as fdc_transform
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';parent=json.loads((ev/'native-audio-r2-preparation.json').read_text());base=Path(parent['candidate']);old=parent['sourceSHA256'];assert len(old)==224
 for n,h in old.items():assert sha(base/n)==h,n
 cpu=json.loads((ev/'t80-control-cone-results.json').read_text());fdc=json.loads((ev/'u765-control-cone-results.json').read_text())
 assert cpu['state']=='passed-CPU-control-cone-regressions' and fdc['state']=='passed-joint-FDC-behavior-and-fault-probes'
 assert cpu['transformSHA256']==sha(ROOT/'tools/prepare_t80_control_cone.py') and fdc['transformSHA256']==sha(ROOT/'tools/prepare_u765_control_cone.py')
 changes={'src/fpga/core/T80/T80.vhd':cpu_transform((base/'src/fpga/core/T80/T80.vhd').read_text()),'src/fpga/core/u765.sv':fdc_transform((base/'src/fpga/core/u765.sv').read_text())}
 expected=re.sub(r'\bT80\b','T80_block_io',changes['src/fpga/core/T80/T80.vhd'])
 for profile in ['instruction','ports','interrupt']:
  c=cpu['cases'][profile];assert c['state']=='passed';assert hashlib.sha256(expected.encode()).hexdigest()==c['generatedSHA256']['T80_block_io.vhd']
  for n,h in c['baselineSHA256'].items():assert sha(base/'src/fpga/core/T80'/n)==h
 expected=changes['src/fpga/core/u765.sv'];anchor='always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers'
 expected=expected.replace(anchor,anchor.replace('begin\n','begin : fdc_test\n',1));expected=re.sub(r'\bu765_dpram\b','u765_byte_predicate_dpram',re.sub(r'\bmodule u765\b','module u765_byte_predicate',expected))
 for n in ['u765-control-cone-native-a1','u765-control-cone-matrix-a1']:
  c=fdc['cases'][n];assert hashlib.sha256(expected.encode()).hexdigest()==c['generatedSHA256']['u765_byte_predicate.sv']
 out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-joint-r2-',dir=ROOT/'build'))
 for n in old:
  p=out/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,p)
 for n,s in changes.items():(out/n).write_text(s)
 after={n:sha(out/n) for n in old};assert {n for n in old if after[n]!=old[n]}==set(changes)
 m=json.loads((base/'build/quartus-input-manifest.json').read_text());m['sourceSHA256']=after;m['candidateChanges'].append('Joint repair: direct block operand/terminal CPU predicates plus prefix-toggle ID16 and atomic FDC terminal/triple predicates plus separate seek arithmetic; no new capture delay or SDC')
 (out/'build/quartus-input-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
 extras=['build/quartus-input-manifest.json']
 for n in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_native_fullcore_pad.tcl']:
  shutil.copy2(ROOT/'build/native-audio-r1-audit-tools'/n,out/n);extras.append(n)
 for folder,n in [('cpu-block-io-consumer-review-tools','audit_cpu_consumers.tcl'),('fdc-byte-consumer-review-tools','audit_fdc_consumers.tcl')]:
  shutil.copy2(ROOT/'build'/folder/n,out/n);extras.append(n)
 archive=out.with_suffix('.tar.gz')
 with tarfile.open(archive,'w:gz') as t:
  for n in list(after)+extras:t.add(out/n,arcname=n)
 result={'state':'prepared-joint-strict-map-only','candidate':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'inputCount':len(after),'sourceSHA256':after,'sourceManifestSHA256':sha(out/'build/quartus-input-manifest.json'),'changedInputs':list(changes),'proofSHA256':{n:sha(ev/n) for n in ['t80-control-cone-results.json','u765-control-cone-results.json']},'parentSHA256':sha(ev/'native-audio-r2-preparation.json'),'toolSHA256':sha(Path(__file__)),'limits':'Fresh joint diagnostic measurement candidate. Verify keep-temporary synthesis/added predicate clocks/all consumers/RAM/PLL/ROM/constraints before fit. Strict inherited SDC, frozen references unchanged; no assembly/deploy.'}
 (ev/'native-joint-r2-preparation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['candidate','archive','archiveSHA256','sourceManifestSHA256']},indent=2))
if __name__=='__main__':main()
