#!/usr/bin/env python3
"""Freeze direct one-hot ID16 bank selection over immutable joint-r2."""
import hashlib,json,shutil,tempfile,tarfile
from pathlib import Path
from prepare_t80_bank_reused_onehot import cpu_transform,reg_transform,pack_transform

ROOT=Path(__file__).resolve().parents[1]
EV=ROOT/'research/companion/diagnostic-target'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parent=json.loads((EV/'native-joint-r2-preparation.json').read_text())
    base=Path(parent['candidate']); old=parent['sourceSHA256']
    for name,digest in old.items(): assert sha(base/name)==digest,name
    proof_path=EV/'native-cpu-bank-reused-onehot-proof.json'
    proof=json.loads(proof_path.read_text())
    assert proof['state']=='passed' and proof['negative']['state']=='expected-read-selector-mutation-detected'
    assert proof['toolSHA256']['transform']==sha(ROOT/'tools/prepare_t80_bank_reused_onehot.py')
    assert proof['toolSHA256']['runner']==sha(ROOT/'tools/run_t80_bank_reused_onehot_proof.py')
    assert proof['evidenceSHA256']['tools/test_t80_bank_reused_onehot_cpu.py']==sha(ROOT/'tools/test_t80_bank_reused_onehot_cpu.py')
    assert set(proof['cases'])=={'block','extended','ports','instruction','interrupt'}
    for case in proof['cases'].values(): assert case['state']=='passed'
    transforms={'T80.vhd':cpu_transform,'T80_Reg.vhd':reg_transform,'T80_Pack.vhd':pack_transform}
    changes={'src/fpga/core/T80/'+n:fn((base/'src/fpga/core/T80'/n).read_text()) for n,fn in transforms.items()}
    out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-cpu-bank-onehot-r7-',dir=ROOT/'build'))
    for n in old:
        q=out/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,q)
    for n,text in changes.items():(out/n).write_text(text)
    after={n:sha(out/n) for n in old}
    assert {n for n in old if old[n]!=after[n]}==set(changes)
    manifest=json.loads((base/'build/quartus-input-manifest.json').read_text())
    manifest['sourceSHA256']=after
    manifest['candidateChanges'].append('Direct prioritized one-hot ID16 bank select feeds existing per-bank inc/dec values; r4 bank-local writes retained; no new state or SDC.')
    (out/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    extras=['build/quartus-input-manifest.json']
    for n in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_fdc_consumers.tcl','audit_cpu_consumers.tcl']:
        shutil.copy2(base/n,out/n);extras.append(n)
    shutil.copy2(ROOT/'tools/audit_native_fullcore_pad.tcl',out/'audit_native_fullcore_pad.tcl');extras.append('audit_native_fullcore_pad.tcl')
    archive=out.with_suffix('.tar.gz')
    with tarfile.open(archive,'w:gz') as t:
        for n in list(after)+extras:t.add(out/n,arcname=n)
    fw=json.loads((EV/'native-fullcore-firmware-rebuild.json').read_text())
    assert fw['state']=='passed-byte-identical-frozen-ROM' and fw['romSHA256']==sha(out/'src/firmware/firmware.hex')
    result={'state':'prepared-cpu-bank-reused-onehot-r7-map-only','candidate':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'inputCount':len(after),'sourceSHA256':after,'sourceManifestSHA256':sha(out/'build/quartus-input-manifest.json'),'changedInputs':list(changes),'proofSHA256':sha(proof_path),'parentPreparationSHA256':sha(EV/'native-joint-r2-preparation.json'),'firmwareProofSHA256':sha(EV/'native-fullcore-firmware-rebuild.json'),'limits':'Strict isolated map only. Existing r6 and frozen references unchanged. No fit/assembly/deployment from preparation.'}
    gates={'state':'source-FW-IP-constraints-reviewed-map-pending','inputCount':len(after),'changedInputs':list(changes),'manifestSHA256':result['sourceManifestSHA256'],'firmwareProofSHA256':result['firmwareProofSHA256'],'constraints':'Strict unchanged two vendor exceptions; no new SDC or timing exceptions.','preselectedGates':'>=0.8ns main register-file setup gain at both slow corners vs archived r2; no other focused CPU/FDC regression >0.8ns; focused holds >=0; no new combinational-boundary FFs; unchanged RAM/ROM/clocks/PAD; <=2000 extra ALUTs vs23528 baseline. Any failed gate rejects with no fit.','runtimeReference':'Latest full-core fit2h33m42; prior3h04m39; history1h27m35–4h41 plus audits and placement variability. Report before any fit.','limits':'Map only; no fit from preparation.'}
    (EV/'native-cpu-bank-onehot-r7-preparation.json').write_text(json.dumps(result,indent=2)+'\n')
    (EV/'native-cpu-bank-onehot-r7-source-gates.json').write_text(json.dumps(gates,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['candidate','archive','archiveSHA256','sourceManifestSHA256']},indent=2))
if __name__=='__main__': main()
