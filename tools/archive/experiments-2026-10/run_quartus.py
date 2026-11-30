#!/usr/bin/env python3
"""Run an isolated synthesis or full build from an exported SpectrumDeck tree."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import time


def validate_supervisor_memory(root, manifest):
    """Reject incomplete initializers and metadata/RTL capacity mismatches."""
    capacity = manifest.get('romBytes')
    if type(capacity) is not int or capacity not in (16384, 32768):
        raise SystemExit('Unsupported supervisor ROM capacity')
    source = (root / 'src/fpga/core/core_top.sv').read_text()
    rom = re.search(r'sprom\s*#\(\s*\.aw\((\d+)\),\s*\.dw\(32\),\s*\.MEM_INIT_FILE\("../../firmware/firmware.hex"\)\s*\)\s*pico_rom\s*\(', source)
    ram = re.search(r'begin\s*:\s*picoram\s+spram\s*#\(\s*\.aw\((\d+)\),\s*\.dw\(8\)', source)
    if not rom or not ram or (4 << int(rom[1])) != capacity or (4 << int(ram[1])) != manifest.get('ramBytes', 16384):
        raise SystemExit('Supervisor RTL memory depths do not match verified capacity')
    words = (root / 'src/firmware/firmware.hex').read_text().split()
    if len(words) != capacity // 4 or any(not re.fullmatch('[0-9a-fA-F]{8}', w) for w in words):
        raise SystemExit('Expected a complete valid supervisor ROM initializer')
    return capacity // 4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['map', 'fit', 'sta', 'asm', 'full'])
    parser.add_argument('--quartus-bin', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    project = root / 'src/fpga'
    manifest = json.loads((root / 'build/firmware/build-manifest.json').read_text())
    firmware = root / 'src/firmware/firmware.hex'
    if manifest['resetVector'] != 0 or hashlib.sha256(firmware.read_bytes()).hexdigest() != manifest['firmwareHexSHA256']:
        raise SystemExit('Verified firmware manifest does not match the synthesis initializer')
    validate_supervisor_memory(root, manifest)
    name = 'quartus_sh' if args.stage == 'full' else 'quartus_' + args.stage
    binary = str(args.quartus_bin / name) if args.quartus_bin else shutil.which(name)
    if not binary:
        raise SystemExit(f'Missing {name}; provide --quartus-bin')
    commands = [binary, '--flow', 'compile', 'ap_core'] if args.stage == 'full' else [binary, 'ap_core']
    version = subprocess.check_output([binary, '--version'], text=True).strip()
    output = root / 'build/quartus'
    output.mkdir(parents=True, exist_ok=True)
    status_path = output / (args.stage + '-status.json')
    status = {'stage': args.stage, 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'state': 'running', 'driverPID': os.getpid(), 'command': commands,
              'version': version, 'firmwareHexSHA256': manifest['firmwareHexSHA256']}
    status_path.write_text(json.dumps(status, indent=2) + '\n')
    start = time.monotonic()
    with (output / (args.stage + '.log')).open('w') as log:
        result = subprocess.run(commands, cwd=project, stdout=log, stderr=subprocess.STDOUT)
    status.update(state='completed' if result.returncode == 0 else 'failed', exitCode=result.returncode,
                  completedAtUTC=datetime.now(timezone.utc).isoformat(), elapsedSeconds=round(time.monotonic() - start, 2))
    status_path.write_text(json.dumps(status, indent=2) + '\n')
    print(json.dumps(status), flush=True)
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
