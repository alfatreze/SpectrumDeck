#!/usr/bin/env python3
"""Freeze qualified late-ID16-select experiment over immutable joint-r2."""
import hashlib,json,re,shutil,tempfile,tarfile
from pathlib import Path
from prepare_t80_late_id16_select import transform
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';parent=json.loads((ev/'native-joint-r2-preparation.json').read_text());base=Path(parent['candidate']);old=parent['sourceSHA256']
 for n,h in old.items():assert sha(base/n)==h,n
 proof=json.loads((ev/'t80-late-select-results.json').read_text());assert proof['state']=='passed-late-ID16-selection-regressions' and proof['transformSHA256']==sha(ROOT/'tools/prepare_t80_late_id16_select.py')
 for n,h in proof['dependencyTransformsSHA256'].items():assert sha(ROOT/'tools'/n)==h,n
 audio=Path(json.loads((ev/'native-audio-r2-preparation.json').read_text())['candidate']);cpu=transform((audio/'src/fpga/core/T80/T80.vhd').read_text())
 expected=re.sub(r'\bT80\b','T80_block_io',cpu)
 for profile in ['instruction','ports','interrupt']:
  c=proof['cases'][profile];assert c['state']=='passed' and hashlib.sha256(expected.encode()).hexdigest()==c['generatedSHA256']['T80_block_io.vhd']
  for n,h in c['baselineSHA256'].items():assert sha(audio/'src/fpga/core/T80'/n)==h
 out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-cpu-select-r3-',dir=ROOT/'build'))
 for n in old:
  q=out/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,q)
 (out/'src/fpga/core/T80/T80.vhd').write_text(cpu)
 after={n:sha(out/n) for n in old};assert {n for n in old if old[n]!=after[n]}=={'src/fpga/core/T80/T80.vhd'}
 m=json.loads((base/'build/quartus-input-manifest.json').read_text());m['sourceSHA256']=after;m['candidateChanges'].append('CPU ID16 per-DOR-word arithmetic before late existing RegAddrA mux; kept combinational boundary, no new capture/state/clock/SDC. FDC/audio/firmware unchanged from joint-r2.')
 (out/'build/quartus-input-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
 extras=['build/quartus-input-manifest.json']
 for n in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_fdc_consumers.tcl']:
  shutil.copy2(base/n,out/n);extras.append(n)
 shutil.copy2(ROOT/'tools/audit_native_fullcore_pad.tcl',out/'audit_native_fullcore_pad.tcl');extras.append('audit_native_fullcore_pad.tcl')
 s=(base/'audit_cpu_consumers.tcl').read_text().replace('main_f0 {ic|cpu|u0|F[0]*}','main_f2 {ic|cpu|u0|F[2]*}\n  main_f0 {ic|cpu|u0|F[0]*}')
 anchor='report_timing -$check -from $group(main_f6) -to $group(main_f0) -npaths 10 -detail full_path -file $corner/f6-f0-$check.rpt'
 assert s.count(anchor)==1;s=s.replace(anchor,anchor+'\n    report_timing -$check -from $group(main_f2) -to $group(main_regfile) -npaths 10 -detail full_path -file $corner/f2-regfile-$check.rpt')
 (out/'audit_cpu_consumers.tcl').write_text(s);extras.append('audit_cpu_consumers.tcl')
 archive=out.with_suffix('.tar.gz')
 with tarfile.open(archive,'w:gz') as t:
  for n in list(after)+extras:t.add(out/n,arcname=n)
 result={'state':'prepared-cpu-select-r3-strict-map-only','candidate':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'inputCount':len(after),'sourceSHA256':after,'sourceManifestSHA256':sha(out/'build/quartus-input-manifest.json'),'changedInputs':['src/fpga/core/T80/T80.vhd'],'proofSHA256':sha(ev/'t80-late-select-results.json'),'parentPreparationSHA256':sha(ev/'native-joint-r2-preparation.json'),'toolSHA256':sha(Path(__file__)),'limits':'CPU select/ID16 experimental map only; all consumers/RAM/clocks/ROM/SDC/area/keep-boundary inference before measurement fit. Frozen r2 references unchanged, no assembly/deploy.'}
 (ev/'native-cpu-select-r3-preparation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['candidate','archive','archiveSHA256','sourceManifestSHA256']},indent=2))
if __name__=='__main__':main()
