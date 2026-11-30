#!/usr/bin/env python3
"""Export only verified source/build inputs; never copy scratch compiler databases."""
import hashlib
import json
from pathlib import Path
import re
import tarfile
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def validate_firmware_contract(root=ROOT):
    """Reject stale firmware metadata or a ROM initializer that does not fit the RTL."""
    root = Path(root)
    manifest_path = root / 'build/firmware/build-manifest.json'
    manifest = json.loads(manifest_path.read_text())
    firmware = root / 'src/firmware/firmware.hex'
    firmware_sha = hashlib.sha256(firmware.read_bytes()).hexdigest()

    capacity = manifest.get('romBytes')
    if type(capacity) is not int or capacity not in (16 * 1024, 32 * 1024):
        raise ValueError(f'Unsupported supervisor ROM capacity: {capacity!r}')
    if manifest.get('resetVector') != 0:
        raise ValueError(f"Supervisor reset vector must be zero, got {manifest.get('resetVector')!r}")
    if manifest.get('firmwareHexSHA256') != firmware_sha:
        raise ValueError('Firmware build manifest SHA does not match firmware.hex')

    source_hashes = manifest.get('sourceSHA256')
    if not isinstance(source_hashes, dict) or not source_hashes:
        raise ValueError('Firmware build manifest has no source hash inventory')
    for relative, expected in source_hashes.items():
        path = root / relative
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f'Firmware source hash is stale or missing: {relative}')

    top = (root / 'src/fpga/core/core_top.sv').read_text()
    match = re.search(
        r'sprom\s*#\(\s*\.aw\((\d+)\),\s*\.dw\(32\),\s*'
        r'\.MEM_INIT_FILE\("../../firmware/firmware.hex"\)\s*\)\s*pico_rom\s*\(',
        top)
    if not match or (4 << int(match.group(1))) != capacity:
        aw = match.group(1) if match else 'unrecognized'
        raise ValueError(f'core_top.sv ROM depth aw={aw} does not match {capacity}-byte firmware manifest')

    words = firmware.read_text().split()
    if len(words) != capacity // 4 or any(not re.fullmatch(r'[0-9a-fA-F]{8}', word) for word in words):
        raise ValueError(f'firmware.hex must contain exactly {capacity // 4} complete 32-bit words')
    return manifest


def main():
    manifest = validate_firmware_contract()
    manifest_path = ROOT / 'build/firmware/build-manifest.json'
    initializer = ROOT / 'src/firmware/firmware.hex'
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
