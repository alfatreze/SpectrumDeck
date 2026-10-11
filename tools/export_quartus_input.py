#!/usr/bin/env python3
"""Export only verified source/build inputs; never copy scratch compiler databases."""
import hashlib
import json
from pathlib import Path
import tarfile
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    manifest_path = ROOT / 'build/firmware/build-manifest.json'
    manifest = json.loads(manifest_path.read_text())
    initializer = ROOT / 'src/firmware/firmware.hex'
    if hashlib.sha256(initializer.read_bytes()).hexdigest() != manifest['firmwareHexSHA256']:
        raise SystemExit('Build the verified firmware first')
    files = []
    for p in sorted((ROOT / 'src').rglob('*')):
        if not p.is_file():
            continue
        if any(part in {'db', 'incremental_db', 'output_files', 'simulation', '__pycache__'} for part in p.relative_to(ROOT / 'src').parts):
            continue
        if p.suffix in {'.o', '.elf', '.bin', '.map', '.qws', '.rpt', '.summary', '.smsg'}:
            continue
        files.append(p)
    files.extend([ROOT / 'tools/run_quartus.py', ROOT / 'tools/run_candidate_flow.py',
                  ROOT / 'tools/audit_timing.tcl', ROOT / 'tools/run_strict_timing_audit.py',
                  ROOT / 'tools/resume_mmio_fit.py', manifest_path])
    identity = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    record = {'upstreamCommit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'branch': subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, text=True).strip(),
              'sourceSHA256': identity, 'firmware': manifest}
    record_path = ROOT / 'build/quartus-input-manifest.json'
    record_path.write_text(json.dumps(record, indent=2) + '\n')
    archive = ROOT / 'build/quartus-input.tar.gz'
    with tarfile.open(archive, 'w:gz') as tf:
        for p in [*files, record_path]:
            tf.add(p, arcname=str(p.relative_to(ROOT)), recursive=False)
    print(f'Exported {len(files)} verified inputs: {archive}')


if __name__ == '__main__':
    main()
