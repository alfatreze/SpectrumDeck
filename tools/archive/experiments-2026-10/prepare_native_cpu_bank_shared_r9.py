#!/usr/bin/env python3
"""Freeze the shared-prefix one-hot CPU read-selector r9 for an isolated map."""
import hashlib, json, shutil, tarfile, tempfile
from pathlib import Path

from prepare_t80_bank_reused_onehot_shared import cpu_transform

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / 'research/companion/diagnostic-target'
PROOF = ROOT / 'build/native-cpu-bank-onehot-shared-r9-proof-retrieved'

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parent = json.loads((EV / 'native-joint-r2-preparation.json').read_text())
    r7 = json.loads((EV / 'native-cpu-bank-onehot-r7-preparation.json').read_text())
    baseline = Path(parent['candidate'])
    r7root = Path(r7['candidate'])
    assert parent['inputCount'] == r7['inputCount'] == 224
    for name, digest in parent['sourceSHA256'].items():
        assert sha(baseline / name) == digest, name
    for name, digest in r7['sourceSHA256'].items():
        assert sha(r7root / name) == digest, name

    profiles = ['block', 'extended', 'ports', 'instruction', 'interrupt']
    proof_rows = {}
    for profile in profiles:
        result = json.loads((PROOF / f'spectrumdeck-r9-final-{profile}/results.json').read_text())
        assert result['state'] == 'passed' and result['fixture'] == profile
        assert result['transformSHA256'] == sha(ROOT / 'tools/prepare_t80_bank_reused_onehot_shared.py')
        assert result['baselineSHA256']['T80.vhd'] == parent['sourceSHA256']['src/fpga/core/T80/T80.vhd']
        assert result['baselineSHA256']['T80_Reg.vhd'] == parent['sourceSHA256']['src/fpga/core/T80/T80_Reg.vhd']
        assert 'PASS paired actual T80' in result['output']
        if profile == 'block':
            assert 'PASS 1048576 bank-selected ID16' in result['output']
        proof_rows[profile] = {
            'resultsSHA256': sha(PROOF / f'spectrumdeck-r9-final-{profile}/results.json'),
            'runnerSHA256': result['runnerSHA256'],
            'transformSHA256': result['transformSHA256'],
            'generatedSHA256': result['generatedSHA256'],
            'baselineSHA256': result['baselineSHA256'],
            'oracle1048576': profile == 'block',
        }
    negative = json.loads((PROOF / 'spectrumdeck-r9-final-negative/results.json').read_text())
    assert negative['state'] == 'failed' and 'Combined CPU WZ mismatch' in negative['output']
    assert negative['transformSHA256'] == sha(ROOT / 'tools/prepare_t80_bank_reused_onehot_shared.py')

    proof_archive = ROOT / 'build/native-cpu-bank-onehot-shared-r9-proof-results.tar.gz'
    proof_input = ROOT / 'build/native-cpu-bank-onehot-shared-r9-proof-input.tar.gz'
    shutil.copy2('/tmp/spectrumdeck-r9-shared-prefix-proof-results.tar.gz', proof_archive)
    shutil.copy2('/tmp/spectrumdeck-r9-shared-prefix-proof-input.tar.gz', proof_input)
    proof = {
        'state': 'passed-shared-prefix-r9-cpu-proof',
        'proofArchiveSHA256': sha(proof_archive),
        'proofInputArchiveSHA256': sha(proof_input),
        'profiles': proof_rows,
        'negative': {'detected': True, 'assertion': 'Combined CPU WZ mismatch',
                     'resultsSHA256': sha(PROOF / 'spectrumdeck-r9-final-negative/results.json')},
        'limits': 'Defined-binary arithmetic oracle and finite paired CPU profiles only; no metavalue, exhaustive opcode/mode, mapped timing, or hardware qualification.'
    }
    (EV / 'native-cpu-bank-shared-r9-proof.json').write_text(json.dumps(proof, indent=2) + '\n')

    out = Path(tempfile.mkdtemp(prefix='spectrumdeck-native-cpu-bank-shared-r9-', dir=ROOT / 'build'))
    for name in r7['sourceSHA256']:
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(r7root / name, target)
    manifest_path = out / 'build/quartus-input-manifest.json'
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(r7root / 'build/quartus-input-manifest.json', manifest_path)
    rel = 'src/fpga/core/T80/T80.vhd'
    (out / rel).write_text(cpu_transform((baseline / rel).read_text()))
    after = {name: sha(out / name) for name in r7['sourceSHA256']}
    assert {name for name in after if after[name] != r7['sourceSHA256'][name]} == {rel}
    assert {name for name in after if after[name] != parent['sourceSHA256'][name]} == {
        'src/fpga/core/T80/T80.vhd', 'src/fpga/core/T80/T80_Reg.vhd', 'src/fpga/core/T80/T80_Pack.vhd'}
    manifest = json.loads(manifest_path.read_text())
    manifest['sourceSHA256'] = after
    manifest['candidateChanges'][-1] = (
        'r9 shares ID16 read selector conditions and priority-prefix terms, then forms the same direct one-hot bank SOP. '
        'Inherits r7 bank-reused increment/decrement datapath. No new state, clock, SDC or timing exception.')
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    extra = ['build/quartus-input-manifest.json']
    for name in ['audit_native_fullcore_map.tcl', 'audit_native_fullcore_clocks.tcl',
                 'audit_fdc_consumers.tcl', 'audit_cpu_consumers.tcl', 'audit_native_fullcore_pad.tcl']:
        shutil.copy2(r7root / name, out / name)
        extra.append(name)
    archive = out.with_suffix('.tar.gz')
    with tarfile.open(archive, 'w:gz') as tar:
        for name in list(after) + extra:
            tar.add(out / name, arcname=name)
    prep = {
        'state': 'prepared-cpu-bank-shared-r9-map-only', 'candidate': str(out),
        'archive': str(archive), 'archiveSHA256': sha(archive), 'inputCount': len(after),
        'sourceSHA256': after, 'sourceManifestSHA256': sha(manifest_path),
        'changedInputs': sorted(name for name in after if after[name] != parent['sourceSHA256'][name]),
        'relativeToR7ChangedInput': rel, 'proofSHA256': sha(EV / 'native-cpu-bank-shared-r9-proof.json'),
        'parentPreparationSHA256': sha(EV / 'native-joint-r2-preparation.json'),
        'firmwareProofSHA256': sha(EV / 'native-fullcore-firmware-rebuild.json'),
        'limits': 'Strict isolated map plus dependent read-only audits only. No fit, assembly, deployment or production RTL update.'
    }
    gates = {
        'state': 'source-FW-IP-constraints-reviewed-map-pending', 'inputCount': len(after),
        'changedInputs': prep['changedInputs'], 'manifestSHA256': prep['sourceManifestSHA256'],
        'firmwareProofSHA256': prep['firmwareProofSHA256'],
        'constraints': 'Strict unchanged vendor exceptions; no new SDC or timing exceptions.',
        'preselectedGates': 'At least +0.8ns main register-file setup gain at both slow corners vs archived joint-r2; no other focused CPU/FDC regression greater than0.8ns; focused holds nonnegative; no new combinational-boundary FFs; unchanged RAM/ROM/clocks/PAD; at most2000 extra ALUTs vs23528 baseline. Any failed gate rejects with no fit.',
        'runtimeReference': 'Latest measured full-core fit2h33m42; prior3h04m39; historical1h27m35–4h41 plus audits and placement variability. This is not a map estimate.',
        'limits': 'Map only; no fit from preparation.'
    }
    (EV / 'native-cpu-bank-shared-r9-preparation.json').write_text(json.dumps(prep, indent=2) + '\n')
    (EV / 'native-cpu-bank-shared-r9-source-gates.json').write_text(json.dumps(gates, indent=2) + '\n')
    print(json.dumps({k: prep[k] for k in ['candidate', 'archive', 'archiveSHA256', 'inputCount', 'sourceManifestSHA256', 'changedInputs']}, indent=2))

if __name__ == '__main__': main()
