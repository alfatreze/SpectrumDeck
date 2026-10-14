#!/usr/bin/env python3
"""Freeze startup correction on measured V6, preserving all earlier exports."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target';prior_path=evidence/'project-export-v6-results.json'
 prior=json.loads(prior_path.read_text());base=ROOT/'build/diagnostic-export-v6'
 for n,h in prior['exportSHA256'].items():assert sha(base/n)==h,n
 out=ROOT/'build/diagnostic-export-v7';assert not out.exists(),'Preserve existing V7'
 body=ROOT/'src/fpga/diagnostic/companion_diagnostic_core_body.svh'
 old=(base/'project/diagnostic/companion_diagnostic_core_body.svh').read_text();new=body.read_text()
 # Fail if unrelated top wiring changes are mixed into this startup export.
 old_tail=old[old.index(' localparam STATIC_VALID='):]
 new_tail=new[new.index(' localparam STATIC_VALID='):];assert old_tail==new_tail
 shutil.copytree(base,out)
 shutil.copyfile(body,out/'project/diagnostic'/body.name)
 startup=ROOT/'src/fpga/diagnostic/companion_diagnostic_startup.sv';shutil.copyfile(startup,out/'project/diagnostic'/startup.name)
 qsf=out/'project/diagnostic.qsf';qsf.write_text(qsf.read_text()+'\nset_global_assignment -name SYSTEMVERILOG_FILE "diagnostic/companion_diagnostic_startup.sv"\n')
 hashes={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file()}
 changed=[n for n,h in hashes.items() if prior['exportSHA256'].get(n)!=h]
 assert set(changed)=={'project/diagnostic/companion_diagnostic_core_body.svh','project/diagnostic/companion_diagnostic_startup.sv','project/diagnostic.qsf'},changed
 record={**prior,'state':'startup-policy-candidate-not-mapped-not-deployable','parentEvidenceSHA256':sha(prior_path),'exportSHA256':hashes,'changedFiles':changed,
 'startupChange':{'coldHoldEdges':65536,'stableLockEdges':16,'faultRecovery':'Bitstream reload; PLL reset held after synchronized lock loss, no transport reset/reuse',
 'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [body,startup,Path(__file__)]}},
 'gates':['Native final export replay','New map for changed startup/PLL reset paths; V6 map remains prior evidence','Scoped CDC/reset/RAM clock/I/O/DDIO contracts','Measured estimate before fit','Allfour physical corners/packing/electrical before assembly/device']}
 dest=evidence/'project-export-v7-results.json';assert not dest.exists();dest.write_text(json.dumps(record,indent=2)+'\n')
 print('V7 frozen: startup component/body and source assignment only; V6 counting/firmware/font/constraints/pins preserved')
if __name__=='__main__':main()
