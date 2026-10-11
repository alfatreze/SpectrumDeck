#!/usr/bin/env python3
"""Fit a verified mapped MMIO candidate and audit all corners; never assemble."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-root', required=True, type=Path)
    parser.add_argument('--quartus-bin', required=True, type=Path)
    parser.add_argument('--verified-inputs', required=True, type=Path)
    parser.add_argument('--audits-only', action='store_true',
                        help='Reuse completed fit/STA; preserve original status in a separate review directory')
    parser.add_argument('--wait-for-flow-root', type=Path,
                        help='Serialize audit recovery after another candidate finishes map/post-map')
    args = parser.parse_args()
    root = args.candidate_root.resolve()
    output = root / ('build/mmio-fit-review-recovery' if args.audits_only else 'build/mmio-fit-review')
    output.mkdir(parents=True, exist_ok=True)
    hashes = json.loads(args.verified_inputs.read_text())
    status = {'state': 'preflight', 'completedStages': [],
              'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'qualification': 'diagnostic fit and all-corner baseline/strict timing; no assembly or deployment'}

    def save():
        status['updatedAtUTC'] = datetime.now(timezone.utc).isoformat()
        path = output / 'status.json'
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(status, indent=2) + '\n')
        temporary.replace(path)

    def verify():
        for relative, expected in hashes.items():
            if hashlib.sha256((root / relative).read_bytes()).hexdigest() != expected:
                raise RuntimeError('Verified source changed: ' + relative)

    def stage(name, command):
        status.update(state='running', activeStage=name)
        save()
        with (output / (name + '.log')).open('w') as log:
            subprocess.run(command, cwd=root / 'src/fpga', stdout=log,
                           stderr=subprocess.STDOUT, check=True)
        status['completedStages'].append(name)
        save()

    save()
    try:
        for dependency in ['tools/run_strict_timing_audit.py', 'tools/mmio-control-audit.tcl']:
            if not (root / dependency).is_file():
                raise RuntimeError('Required audit dependency missing before fit: ' + dependency)
        verify()
        status['auditToolSHA256'] = {
            relative: hashlib.sha256((root / relative).read_bytes()).hexdigest()
            for relative in ['tools/resume_mmio_fit.py', 'tools/run_strict_timing_audit.py',
                             'tools/mmio-control-audit.tcl']}
        if args.wait_for_flow_root:
            dependency_status = args.wait_for_flow_root / 'build/quartus/candidate-flow-status.json'
            status.update(state='waiting-for-sector-flow', dependencyStatus=str(dependency_status))
            save()
            while True:
                dependency = json.loads(dependency_status.read_text())
                if dependency['state'] in ['completed', 'failed']:
                    status['dependencyOutcome'] = dependency['state']
                    break
                time.sleep(20)
        for relative in ['build/quartus/map-status.json',
                         'build/quartus/mmio-control-audit-status.json']:
            if json.loads((root / relative).read_text())['state'] != 'completed':
                raise RuntimeError('Required map/audit incomplete: ' + relative)
        (output / 'verified-inputs.json').write_text(json.dumps(hashes, indent=2) + '\n')
        if args.audits_only:
            previous = json.loads((root / 'build/mmio-fit-review/status.json').read_text())
            if not all(name in previous.get('completedStages', []) for name in ['fit', 'sta']):
                raise RuntimeError('Audit recovery requires completed fit and standard STA')
            status['reusedStages'] = ['fit', 'sta']
            status['originalOutcome'] = previous
        else:
            for name in ['fit', 'sta']:
                stage(name, ['python3', str(root / 'tools/run_quartus.py'), name,
                             '--quartus-bin', str(args.quartus_bin)])
        spec = importlib.util.spec_from_file_location('strict', root / 'tools/run_strict_timing_audit.py')
        strict = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(strict)
        strict_output = output / 'strict-inputs'
        strict_output.mkdir(exist_ok=True)
        strict.prepare(root, strict_output)
        base = (root / 'tools/mmio-control-audit.tcl').read_text()
        for mode in ['baseline', 'strict']:
            script = base.replace('set post_map [expr {[lsearch -exact $quartus(args) {--post-map}] >= 0}]',
                                  'set post_map 0')
            script = script.replace('check_timing -file', '''foreach {label direction pattern} {
    cpu_from from {ic|cpu|*}
    cpu_to to {ic|cpu|*}
    tape_from from {ic|tape|*}
    turbosound_to to {ic|turbosound|*}
} {
    set nodes [get_registers $pattern]
    if {[get_collection_size $nodes] == 0} { error "Missing exception scope: $label" }
    foreach check {setup hold} {
        report_timing -$check -$direction $nodes -npaths 10 -detail full_path -file $report_dir/$label-$check.rpt
    }
}
check_timing -file''')
            if mode == 'strict':
                script = script.replace('\nread_sdc\n', '\nread_sdc "' + str(strict_output / 'strict-apf.sdc') + '"\n')
            script = script.replace('update_timing_netlist\n',
                                    'foreach model {slow fast} {\nforeach temperature {0 85} {\n'
                                    'set_operating_conditions -model $model -temperature $temperature -voltage 1100\n'
                                    'update_timing_netlist\n', 1)
            script = script.replace('set report_dir ../../build/timing-audit-mmio-control',
                                    'set report_dir "' + str(output / mode) + '/$model-1100mV-${temperature}C"')
            script = script.replace('delete_timing_netlist\n', '}\n}\ndelete_timing_netlist\n')
            path = output / (mode + '-all-corners.tcl')
            path.write_text(script)
            stage(mode + '-all-corners', [str(args.quartus_bin / 'quartus_sta'), '-t', str(path)])
        verify()
        for relative, expected in status['auditToolSHA256'].items():
            if hashlib.sha256((root / relative).read_bytes()).hexdigest() != expected:
                raise RuntimeError('Audit tool changed during review: ' + relative)
        status.update(state='completed', activeStage=None)
    except Exception as error:
        status.update(state='failed', error=str(error))
        raise
    finally:
        save()


if __name__ == '__main__':
    main()
