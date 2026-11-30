#!/usr/bin/env python3
"""Independent APF raster simulation; no PLL, target, or device qualification."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sync-negative', action='store_true')
    args = parser.parse_args()
    name = 'companion-diagnostic-raster-negative' if args.sync_negative else 'companion-diagnostic-raster-test'
    out = ROOT / 'build' / name
    out.mkdir(parents=True, exist_ok=True)
    sources = ['src/fpga/core/companion_diagnostic_raster.sv',
               'tests/tb_companion_diagnostic_raster.sv', 'tools/test_companion_diagnostic_raster.py']
    generated = out / 'raster-at-run.sv'
    text = (ROOT / sources[0]).read_text()
    if args.sync_negative:
        anchor = 'horizontal==4;'
        if text.count(anchor) != 1:
            raise ValueError('Sync negative anchor drift')
        text = text.replace(anchor, 'horizontal==2;')
    generated.write_text(text)
    fixture = out / 'fixture-at-run.sv'
    fixture.write_bytes((ROOT / sources[1]).read_bytes())
    commands = [['iverilog', '-g2012', '-s', 'tb_companion_diagnostic_raster', '-o',
                 str(out / 'test.vvp'), str(generated), str(fixture)],
                ['vvp', str(out / 'test.vvp')]]
    for index, command in enumerate(commands):
        run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=60)
        (out / ('compile.log' if index == 0 else 'run.log')).write_text(run.stdout + run.stderr)
        if index == 0 and run.returncode:
            raise SystemExit(run.stdout + run.stderr)
    if args.sync_negative:
        if not run.returncode or 'HS too close to VS' not in run.stdout:
            raise SystemExit('Sync counterexample missed: ' + run.stdout + run.stderr)
    elif run.returncode or 'PASS diagnostic raster' not in run.stdout:
        raise SystemExit(run.stdout + run.stderr)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    result = {
        'state': 'expected-counterexample' if args.sync_negative else 'passed',
        'result': run.stdout.strip(),
        'sourceSHA256': {n: sha(ROOT / n) for n in sources},
        'generatedSHA256': sha(generated), 'fixtureSHA256': sha(fixture),
        'preservedFailures': {p.name: sha(p) for p in sorted(out.glob('initial-*'))},
        'referenceSHA256': {str(p): sha(p) for p in [
            Path('/tmp/spectrumdeck-analogue-pocket-dev-skill/references/repo-src/core_top.template.v'),
            Path('/tmp/spectrumdeck-analogue-pocket-dev-skill/references/hardware-video-audio-input.md')]},
        'tools': {n: {'binarySHA256': sha(Path(shutil.which(n))),
                      'version': subprocess.run([n, '-V'], capture_output=True, text=True).stdout.strip()}
                  for n in ['iverilog', 'vvp']},
        'geometry': {'totalWidth': 400, 'totalHeight': 512, 'activeWidth': 320,
                     'activeHeight': 240, 'activeOrigin': [16, 16], 'hsClock': 4,
                     'vsClock': [0, 0], 'configuredPixelHz': 12288000,
                     'calculatedFrameHz': 60},
        'qualification': 'Isolated binary ideal-clock raster simulation. Every output word of two frames checked; disabled/default clock configurations, active/reset restart and stopped-clock hold checked. Configuration is a caller assertion, not a physical frequency/PLL/90-degree phase observation. No text/status/input/CPU/transport/top integration, physical timing/CDC/packing, APF scaler or Pocket qualification. Production inputs unchanged.'
    }
    evidence = ROOT / 'research/companion/diagnostic-target' / ('raster-negative-results.json' if args.sync_negative else 'raster-results.json')
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(result, indent=2) + '\n')
    print(run.stdout.strip())


if __name__ == '__main__':
    main()
