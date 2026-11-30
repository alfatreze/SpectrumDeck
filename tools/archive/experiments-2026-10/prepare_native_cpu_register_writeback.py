#!/usr/bin/env python3
"""Freeze proof-bound per-register writeback over immutable selected joint-r2."""
import hashlib,json,re,shutil,tempfile,tarfile
from pathlib import Path
from prepare_t80_register_writeback import cpu_transform,reg_transform,pack_transform
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';parent=json.loads((ev/'native-joint-r2-preparation.json').read_text());base=Path(parent['candidate']);old=parent['sourceSHA256']
 for n,h in old.items():assert sha(base/n)==h,n
 proof=json.loads((ev/'t80-register-writeback-results.json').read_text());assert proof['state']=='passed-register-writeback-regressions'
 assert proof['inputSHA256']['tools/prepare_t80_register_writeback.py']==sha(ROOT/'tools/prepare_t80_register_writeback.py')
 transforms={'T80.vhd':cpu_transform,'T80_Reg.vhd':reg_transform,'T80_Pack.vhd':pack_transform}
 changes={'src/fpga/core/T80/'+n:fn((base/'src/fpga/core/T80'/n).read_text()) for n,fn in transforms.items()}
 for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']:
  assert proof['inputSHA256']['baseline/'+n+'.vhd']==sha(base/'src/fpga/core/T80'/(n+'.vhd'))
 before=(base/'src/fpga/core/T80/T80.vhd').read_text();after_cpu=changes['src/fpga/core/T80/T80.vhd']
 assert before[before.index('\tprocess ('):before.index('\tTmpAddr2 <=')]==after_cpu[after_cpu.index('\tprocess ('):after_cpu.index('\tTmpAddr2 <=')]
 before_reg=(base/'src/fpga/core/T80/T80_Reg.vhd').read_text();after_reg=changes['src/fpga/core/T80/T80_Reg.vhd']
 assert before_reg[before_reg.index('\n\tDOAH <='):]==after_reg[after_reg.index('\n\tDOAH <='):]
 expected=re.sub(r'\bT80\b','T80_block_io',changes['src/fpga/core/T80/T80.vhd'].replace('entity work.T80_Reg','entity work.T80_Reg_WB'))
 regexpected=re.sub(r'\bT80_Reg\b','T80_Reg_WB',changes['src/fpga/core/T80/T80_Reg.vhd'])
 for profile in ['block','extended','instruction','ports','interrupt']:
  c=proof['cases'][profile];assert c['state']=='passed'
  # Block/extended inject a capture observer; other three CPU bodies bind byte-for-byte.
  if profile not in ['block','extended']: assert hashlib.sha256(expected.encode()).hexdigest()==c['generatedSHA256']['T80_block_io.vhd']
  assert hashlib.sha256(regexpected.encode()).hexdigest()==c['generatedSHA256']['T80_Reg_WB.vhd']
  for name in transforms:
   assert proof['evidenceSHA256']['cpu-'+profile+'/real-binding/'+name]==hashlib.sha256(changes['src/fpga/core/T80/'+name].encode()).hexdigest()
 assert proof['cases']['register-positive']['state']=='passed' and proof['cases']['register-negative']['state']=='expected-negative-detected'
 out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-cpu-writeback-r4-',dir=ROOT/'build'))
 for n in old:
  q=out/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,q)
 for n,text in changes.items():(out/n).write_text(text)
 after={n:sha(out/n) for n in old};assert {n for n in old if old[n]!=after[n]}==set(changes)
 m=json.loads((base/'build/quartus-input-manifest.json').read_text());m['sourceSHA256']=after;m['candidateChanges'].append('CPU bank-local increment/decrement writeback and qualified byte strobes; same edges/write enables/restore priority. No new state/SDC; other consumers retain r2 ID16.')
 (out/'build/quartus-input-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
 extras=['build/quartus-input-manifest.json']
 for n in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_fdc_consumers.tcl','audit_cpu_consumers.tcl']:
  shutil.copy2(base/n,out/n);extras.append(n)
 shutil.copy2(ROOT/'tools/audit_native_fullcore_pad.tcl',out/'audit_native_fullcore_pad.tcl');extras.append('audit_native_fullcore_pad.tcl')
 archive=out.with_suffix('.tar.gz')
 with tarfile.open(archive,'w:gz') as t:
  for n in list(after)+extras:t.add(out/n,arcname=n)
 result={'state':'prepared-cpu-writeback-r4-strict-map-only','candidate':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'inputCount':len(after),'sourceSHA256':after,'sourceManifestSHA256':sha(out/'build/quartus-input-manifest.json'),'changedInputs':list(changes),'proofSHA256':sha(ev/'t80-register-writeback-results.json'),'parentPreparationSHA256':sha(ev/'native-joint-r2-preparation.json'),'toolSHA256':sha(Path(__file__)),'limits':'CPU writeback map experiment only; require all-consumer gain/holds, no new state, RAM/ROM/clock/PAD/area/effective constraints. No fit/assembly/deploy from preparation.'}
 firmware=json.loads((ev/'native-fullcore-firmware-rebuild.json').read_text())
 assert firmware['state']=='passed-byte-identical-frozen-ROM' and firmware['romSHA256']==sha(out/'src/firmware/firmware.hex')
 gates={'state':'source-FW-IP-constraints-reviewed-map-pending','inputCount':len(after),'changedInputs':list(changes),'manifestSHA256':result['sourceManifestSHA256'],'firmwareProofSHA256':sha(ev/'native-fullcore-firmware-rebuild.json'),'constraints':'Strict unchanged two vendor exceptions; no adoption of positive audio comparison.','preselectedGates':'>=0.8ns overall main register-file gain at both slow corners vs archived r2; no other CPU/FDC regression >0.8ns; all focused holds >=0; no new combinational-boundary FFs; unchanged RAM/ROM/clocks/PAD; <=2000 extra ALUTs vs23528 parent; no ignored netlist-phase option.','limits':'Map only. Latest fit reference2h33m42; prior3h04m39; range1h27m35–4h41m plus audits/placement variability. No assembly/deployment.'}
 (ev/'native-cpu-writeback-r4-source-gates.json').write_text(json.dumps(gates,indent=2)+'\n')
 (ev/'native-cpu-writeback-r4-preparation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['candidate','archive','archiveSHA256','sourceManifestSHA256']},indent=2))
if __name__=='__main__':main()
