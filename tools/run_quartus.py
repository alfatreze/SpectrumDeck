#!/usr/bin/env python3
"""Run an isolated synthesis or full build from an exported SpectrumDeck tree."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time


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
    if len(firmware.read_text().split()) != 4096:
        raise SystemExit('Expected a fully initialized 4096-word supervisor ROM')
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
