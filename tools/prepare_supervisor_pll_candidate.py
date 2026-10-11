#!/usr/bin/env python3
"""Integrate verified PLL outputs into a new immutable diagnostic export."""
import argparse
import hashlib
import json
import shutil
import tarfile
import tempfile
from pathlib import Path
from prepare_supervisor_clock_wiring import migrate

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-review', required=True, type=Path)
    parser.add_argument('--pll-directory', required=True, type=Path)
    args = parser.parse_args()
    evidence = ROOT / 'research/companion/supervisor-pll'
    if (evidence / 'preparation.json').exists():
        parser.error('Preparation already exists; preserve the previous export')
    review = json.loads(args.base_review.read_text())
    base = Path(review['candidate'])
    manifest = json.loads((base / 'build/quartus-input-manifest.json').read_text())
    for name, digest in manifest['sourceSHA256'].items():
        if sha(base / name) != digest:
            raise RuntimeError('Base source changed: ' + name)
    pll = json.loads((args.pll_directory / 'worker.json').read_text())
    if pll['state'] != 'complete' or pll['returnCode'] != 0:
        raise RuntimeError('PLL generator did not complete successfully')
    for name, digest in pll['outputSHA256'].items():
        if sha(args.pll_directory / name) != digest:
            raise RuntimeError('PLL output changed: ' + name)
    candidate = Path(tempfile.mkdtemp(prefix='spectrumdeck-supervisor-pll-', dir=ROOT / 'build'))
    names = list(manifest['sourceSHA256'])
    for name in names + ['build/quartus-input-manifest.json']:
        dest = candidate / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(base / name, dest)
    top = candidate / 'src/fpga/core/core_top.sv'
    top.write_bytes(migrate(top.read_bytes()))
    qsf = candidate / 'src/fpga/ap_core.qsf'
    raw = qsf.read_bytes()
    old = b'set_global_assignment -name QIP_FILE core/mf_pllbase.qip'
    sip = b'set_global_assignment -name SIP_FILE core/mf_pllbase.sip\r\n'
    if raw.count(old) != 1 or raw.count(sip) != 1:
        raise RuntimeError('Unexpected main PLL project assignments')
    qsf.write_bytes(raw.replace(old, b'set_global_assignment -name QIP_FILE core/spectrumdeck_main_pll/spectrumdeck_main_pll.qip').replace(sip, b''))
    for source in sorted((args.pll_directory / 'generated').iterdir()):
        if not source.is_file():
            raise RuntimeError('Unexpected generated directory')
        name = 'src/fpga/core/spectrumdeck_main_pll/' + source.name
        dest = candidate / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        names.append(name)
    manifest.update(sourceSHA256={name: sha(candidate / name) for name in names},
                    candidateChanges=manifest['candidateChanges'] + [
                        'Generated Lite25.1 112/56/7MHz PLL for 5CEBA4F23C8 speed8',
                        'Supervisor-only clock migration; original guest/video divider retained',
                        'Main PLL QIP replaced, old simulation SIP removed; ordinary SDC unchanged'],
                    pllGeneration=pll)
    (candidate / 'build/quartus-input-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    archive = ROOT / 'build/supervisor-pll-input.tar.gz'
    with tarfile.open(archive, 'w:gz') as tf:
        for name in names + ['build/quartus-input-manifest.json']:
            tf.add(candidate / name, arcname=name, recursive=False)
    for name, digest in json.loads((base / 'build/quartus-input-manifest.json').read_text())['sourceSHA256'].items():
        if sha(base / name) != digest:
            raise RuntimeError('Base input mutated: ' + name)
    record = {'state': 'prepared-not-mapped', 'candidate': str(candidate),
              'baseReview': str(args.base_review), 'baseReviewSHA256': sha(args.base_review),
              'sourceCommit': manifest['upstreamCommit'], 'archive': str(archive),
              'archiveSHA256': sha(archive), 'candidateSourceSHA256': manifest['sourceSHA256'],
              'toolSHA256': {str(p.relative_to(ROOT)): sha(p) for p in [Path(__file__), ROOT / 'tools/prepare_supervisor_clock_wiring.py']},
              'baseInputsUnchanged': True, 'productionSourceUnchanged': True,
              'limits': ['Generated vendor IP governed by Altera terms',
                         'No map/fit/clock-consumer qualification or deployment',
                         '32KiB illustrative resource allocation, not companion call-path integration',
                         'Original guest/video divider retained; cross-domain phase behavior needs testing']}
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / 'preparation.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'candidate': str(candidate), 'inputCount': len(names), 'archive': str(archive)}, indent=2))


if __name__ == '__main__':
    main()
