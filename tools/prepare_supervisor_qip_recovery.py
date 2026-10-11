#!/usr/bin/env python3
"""Preserve a failed export and remove its exactly identified QIP self-include."""
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
QIP = 'src/fpga/core/spectrumdeck_main_pll/spectrumdeck_main_pll.qip'
SELF_INCLUDE = b'set_global_assignment -library "spectrumdeck_main_pll" -name QIP_FILE [file join $::quartus(qip_path) "spectrumdeck_main_pll.qip"]\n'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repair(raw):
    if raw.count(SELF_INCLUDE) != 1:
        raise ValueError('Expected precisely one generated QIP self-include')
    fixed = raw.replace(SELF_INCLUDE, b'')
    if b'-name QIP_FILE' in fixed or fixed.count(b'-name VERILOG_FILE') != 1:
        raise ValueError('Unexpected nested QIP or Verilog dependency')
    return fixed


def main():
    evidence = ROOT / 'research/companion/supervisor-pll-qip-recovery'
    if evidence.exists():
        raise RuntimeError('Preserve existing recovery evidence')
    previous = ROOT / 'research/companion/supervisor-pll/preparation.json'
    review = json.loads(previous.read_text())
    base = Path(review['candidate'])
    manifest = json.loads((base / 'build/quartus-input-manifest.json').read_text())
    for name, digest in manifest['sourceSHA256'].items():
        assert sha(base / name) == digest, 'Previous export changed: ' + name
    raw = (base / QIP).read_bytes()
    fixed = repair(raw)
    for invalid in [fixed, raw + SELF_INCLUDE]:
        try:
            repair(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError('Self-include guard failed')
    candidate = Path(tempfile.mkdtemp(prefix='spectrumdeck-supervisor-qip-recovery-', dir=ROOT / 'build'))
    names = list(manifest['sourceSHA256'])
    for name in names:
        dest = candidate / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(base / name, dest)
    (candidate / QIP).write_bytes(fixed)
    hashes = {name: sha(candidate / name) for name in names}
    changed = [name for name in names if hashes[name] != manifest['sourceSHA256'][name]]
    assert changed == [QIP], 'Recovery must change packaging only'
    manifest['sourceSHA256'] = hashes
    manifest['candidateChanges'].append('Remove exactly one generated QIP self-include; all RTL and SDC unchanged')
    (candidate / 'build').mkdir(exist_ok=True)
    (candidate / 'build/quartus-input-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    archive = ROOT / 'build/supervisor-pll-qip-recovery-input.tar.gz'
    assert not archive.exists()
    with tarfile.open(archive, 'w:gz') as tf:
        for name in names + ['build/quartus-input-manifest.json']:
            tf.add(candidate / name, arcname=name, recursive=False)
    for name, digest in json.loads((base / 'build/quartus-input-manifest.json').read_text())['sourceSHA256'].items():
        assert sha(base / name) == digest
    record = {'state':'prepared-not-mapped', 'candidate':str(candidate), 'archive':str(archive),
              'archiveSHA256':sha(archive), 'previousReview':str(previous.relative_to(ROOT)),
              'previousReviewSHA256':sha(previous), 'toolSHA256':sha(Path(__file__)),
              'candidateSourceSHA256':hashes, 'changedInputs':changed, 'previousInputsUnchanged':True,
              'negativeGuards':['missing self-include', 'duplicate self-include'],
              'functionalEvidence':'../supervisor-pll/functional-preflight.json; every RTL, firmware and SDC input byte-identical',
              'qualification':'Packaging recovery only; generated IP retains Altera terms; no fit or deployment'}
    evidence.mkdir(parents=True)
    (evidence / 'preparation.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'candidate':str(candidate), 'verifiedInputs':len(hashes), 'changedInputs':changed}))


if __name__ == '__main__':
    main()
