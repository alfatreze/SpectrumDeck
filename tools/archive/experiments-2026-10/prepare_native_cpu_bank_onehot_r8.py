#!/usr/bin/env python3
"""Freeze the factored-priority r8 CPU candidate for isolated map only."""
import hashlib, json, shutil, tarfile, tempfile
from pathlib import Path
from prepare_t80_bank_reused_onehot_factored import cpu_transform

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / 'research/companion/diagnostic-target'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parent = json.loads((EV/'native-joint-r2-preparation.json').read_text())
    r7 = json.loads((EV/'native-cpu-bank-onehot-r7-preparation.json').read_text())
    proof = json.loads((EV/'native-cpu-bank-onehot-r8-proof-provenance-audit.json').read_text())
    base = Path(parent['candidate'])
    r7root = Path(r7['candidate'])
    assert parent['inputCount'] == r7['inputCount'] == 224
    for name, digest in parent['sourceSHA256'].items():
        assert sha(base/name) == digest, name
    for name, digest in r7['sourceSHA256'].items():
        assert sha(r7root/name) == digest, name
    assert proof['state'] == 'passed-hash-reconciled-r8-proof'
    assert proof['r8TransformSHA256'] == sha(ROOT/'tools/prepare_t80_bank_reused_onehot_factored.py')
    assert proof['candidateGeneratedSourceReconstruction']['matched'] is True
    assert proof['profilesPassed'] == ['block','extended','ports','instruction','interrupt']
    assert proof['wrongSelectorNegative'] == 'detected-at-direct-WZ-observer'

    out = Path(tempfile.mkdtemp(prefix='spectrumdeck-native-cpu-bank-onehot-r8-', dir=ROOT/'build'))
    # Start from the immutable, fully reviewed r7 export so unrelated inputs
    # remain identical; replace only T80 with the proven r8 factorization.
    for name in r7['sourceSHA256']:
        target = out/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(r7root/name, target)
    manifest_path = out/'build/quartus-input-manifest.json'
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(r7root/'build/quartus-input-manifest.json', manifest_path)
    t80_rel = 'src/fpga/core/T80/T80.vhd'
    (out/t80_rel).write_text(cpu_transform((base/t80_rel).read_text()))
    after = {name: sha(out/name) for name in r7['sourceSHA256']}
    assert {name for name in after if after[name] != r7['sourceSHA256'][name]} == {t80_rel}
    assert {name for name in after if after[name] != parent['sourceSHA256'][name]} == {
        'src/fpga/core/T80/T80.vhd', 'src/fpga/core/T80/T80_Reg.vhd', 'src/fpga/core/T80/T80_Pack.vhd'}

    manifest = json.loads(manifest_path.read_text())
    manifest['sourceSHA256'] = after
    manifest['candidateChanges'][-1] = (
        'r8 factors the exact prioritized ID16 bank-read take predicates once and forms direct '
        'one-hot SOP selects; inherits r7 bank-reused increment/decrement datapath. No new state, '
        'clock, SDC or timing exception.')
    manifest_path.write_text(json.dumps(manifest, indent=2)+'\n')
    extra = ['build/quartus-input-manifest.json']
    for name in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl',
                 'audit_fdc_consumers.tcl','audit_cpu_consumers.tcl','audit_native_fullcore_pad.tcl']:
        shutil.copy2(r7root/name, out/name)
        extra.append(name)
    archive = out.with_suffix('.tar.gz')
    with tarfile.open(archive, 'w:gz') as tar:
        for name in list(after)+extra:
            tar.add(out/name, arcname=name)
    result = {
        'state':'prepared-cpu-bank-onehot-r8-map-only', 'candidate':str(out),
        'archive':str(archive), 'archiveSHA256':sha(archive), 'inputCount':len(after),
        'sourceSHA256':after, 'sourceManifestSHA256':sha(manifest_path),
        'changedInputs':sorted(name for name in after if after[name] != parent['sourceSHA256'][name]),
        'relativeToR7ChangedInput':t80_rel, 'proofAuditSHA256':sha(EV/'native-cpu-bank-onehot-r8-proof-provenance-audit.json'),
        'parentPreparationSHA256':sha(EV/'native-joint-r2-preparation.json'),
        'firmwareProofSHA256':sha(EV/'native-fullcore-firmware-rebuild.json'),
        'limits':'Isolated strict map only. No fit, assembly, deployment, or production RTL update.'}
    gates = {
        'state':'source-FW-IP-constraints-reviewed-map-pending', 'inputCount':len(after),
        'changedInputs':result['changedInputs'], 'manifestSHA256':result['sourceManifestSHA256'],
        'firmwareProofSHA256':result['firmwareProofSHA256'],
        'constraints':'Strict unchanged two vendor exceptions; no new SDC or timing exceptions.',
        'preselectedGates':'>=0.8ns main register-file setup gain at both slow corners vs archived r2; no other focused CPU/FDC regression >0.8ns; focused holds >=0; no new combinational-boundary FFs; unchanged RAM/ROM/clocks/PAD; <=2000 extra ALUTs vs23528 baseline. Any failed gate rejects with no fit.',
        'runtimeReference':'Latest full-core fit2h33m42; prior3h04m39; history1h27m35–4h41 plus audits and placement variability. Not an estimate for this map.',
        'limits':'Map only; no fit from preparation.'}
    (EV/'native-cpu-bank-onehot-r8-preparation.json').write_text(json.dumps(result,indent=2)+'\n')
    (EV/'native-cpu-bank-onehot-r8-source-gates.json').write_text(json.dumps(gates,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['candidate','archive','archiveSHA256','inputCount','sourceManifestSHA256','changedInputs']},indent=2))

if __name__ == '__main__':
    main()
