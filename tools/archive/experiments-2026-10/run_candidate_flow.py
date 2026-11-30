#!/usr/bin/env python3
"""Map, validate clock coverage, fit and analyze an isolated candidate.

Completion produces diagnostic reports, not release or hardware qualification.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def check_clock_reports(directory):
    clocks = {}
    for line in (directory / 'clocks.rpt').read_text().splitlines():
        fields = [s.strip() for s in line.split(';')[1:-1]]
        if len(fields) >= 17 and fields[0].startswith('core_top:ic|'):
            clocks[fields[0]] = fields
    for name, rise, fall, edges in [('ce_7mp', 0, 8.929, '1 3 33'),
                                    ('pix_clk', 0, 71.429, '1 17 33'),
                                    ('pix_clk_90', 35.714, 107.143, '9 25 41')]:
        fields = clocks['core_top:ic|' + name]
        if fields[1] != 'Generated' or fields[11] != edges or 'ic|mp1|' not in fields[14]:
            raise RuntimeError(f'Wrong generated-clock relationship for {name}: {fields}')
        for actual, expected in [(float(fields[2]), 142.857), (float(fields[4]), rise), (float(fields[5]), fall)]:
            # APF's reference period rounds to 13.468 ns; propagated PLL clocks
            # therefore differ slightly from nominal 112/7 MHz in TimeQuest.
            if abs(actual - expected) > 0.02:
                raise RuntimeError(f'Wrong waveform for {name}: {fields}')
    coverage = (directory / 'coverage.rpt').read_text()
    for check in ['no_clock', 'multiple_clock', 'generated_clock']:
        match = re.search(r';\s*' + check + r'\s*;\s*(\d+)\s*;', coverage)
        if not match or int(match[1]) != 0:
            raise RuntimeError(f'Clock coverage gate failed: {check}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quartus-bin', required=True, type=Path)
    parser.add_argument('--map-only', action='store_true',
                        help='Stop after synthesis and the post-map clock/endpoint gate')
    parser.add_argument('--wait-for-audit-status', type=Path,
                        help='Wait for this diagnostic audit to complete before using VM resources')
    args = parser.parse_args()
    output = ROOT / 'build/quartus'
    output.mkdir(parents=True, exist_ok=True)
    status = {'state': 'running', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'completedStages': [], 'scope': 'map-only' if args.map_only else 'fit-and-timing',
              'qualification': 'diagnostic only; timing exceptions/I/O/hardware review still required'}
    path = output / 'candidate-flow-status.json'

    def save():
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(status, indent=2) + '\n')
        temporary.replace(path)

    def stage(name, command, cwd=ROOT, log=None):
        status['activeStage'] = name
        save()
        if log:
            with log.open('w') as stream:
                subprocess.run(command, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT, check=True)
        else:
            subprocess.run(command, cwd=cwd, check=True)
        status['completedStages'].append(name)
        save()

    try:
        if args.wait_for_audit_status:
            status.update(state='waiting-for-audit', activeStage=None)
            save()
            while True:
                dependency = json.loads(args.wait_for_audit_status.read_text())
                if dependency['state'] == 'completed':
                    break
                if dependency['state'] == 'failed':
                    raise RuntimeError('Dependency audit failed: ' + str(dependency.get('error')))
                time.sleep(20)
            status['state'] = 'running'
        for name in (['map'] if args.map_only else ['map', 'fit', 'sta']):
            stage(name, [sys.executable, str(ROOT / 'tools/run_quartus.py'), name,
                         '--quartus-bin', str(args.quartus_bin)])
            if name == 'map':
                stage('post-map-clock-audit', [str(args.quartus_bin / 'quartus_sta'), '-t',
                      '../../tools/audit_timing.tcl', '--post-map'], ROOT / 'src/fpga', output / 'post-map-audit.log')
                check_clock_reports(ROOT / 'build/timing-audit-post-map')
                status['completedStages'].append('clock-coverage-gate')
                save()
        if not args.map_only:
            stage('fitted-audit', [str(args.quartus_bin / 'quartus_sta'), '-t', '../../tools/audit_timing.tcl'],
                  ROOT / 'src/fpga', output / 'fitted-audit.log')
            check_clock_reports(ROOT / 'build/timing-audit')
        status.update(state='completed', activeStage=None)
    except Exception as error:
        status.update(state='failed', error=str(error))
        raise
    finally:
        status['updatedAtUTC'] = datetime.now(timezone.utc).isoformat()
        save()


if __name__ == '__main__':
    main()
