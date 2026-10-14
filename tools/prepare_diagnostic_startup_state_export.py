#!/usr/bin/env python3
"""Preserve V7 and freeze explicit cold-state clearing as V8."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target';parent=evidence/'project-export-v7-results.json';prior=json.loads(parent.read_text())
 base=ROOT/'build/diagnostic-export-v7'
 for n,h in prior['exportSHA256'].items():assert sha(base/n)==h,n
 out=ROOT/'build/diagnostic-export-v8';assert not out.exists();shutil.copytree(base,out)
 source=ROOT/'src/fpga/diagnostic/companion_diagnostic_startup.sv';relative='project/diagnostic/'+source.name;shutil.copyfile(source,out/relative)
 hashes={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file()}
 changed=[n for n,h in hashes.items() if prior['exportSHA256'].get(n)!=h];assert changed==[relative],changed
 record={**prior,'state':'explicit-cold-state-candidate-not-mapped-not-deployable','parentEvidenceSHA256':sha(parent),'exportSHA256':hashes,'changedFiles':changed,
 'startupStateChange':{'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [source,Path(__file__)]},'change':'Explicitly clear lock synchronizers/qualification/startup/fault throughout cold hold; retain the same lock fault/lifetime policy',
 'reason':'V7 map omitted qualification/fault register aliases and reported lifecycle held_data[0] without clock; no exclusion or closure assumption'},
 'gates':['Retain and clock every required startup state register in new map','Native final V8 replay','Exact CDC/reset/RAM clock/I/O/DDIO contracts','Allfour physical corners/packing/electrical before assembly/device']}
 (evidence/'project-export-v8-results.json').write_text(json.dumps(record,indent=2)+'\n');print('V8 frozen: only startup component explicit cold-state clearing changed')
if __name__=='__main__':main()
