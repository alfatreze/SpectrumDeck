#!/usr/bin/env python3
"""Compare fitted timing with legacy multicycle exceptions removed.

Read-only with respect to source, QSF and fitted database. Waits for the existing
candidate flow when requested; does not compete with fitting. Reports are
diagnostic at the default timing-netlist corner, not all-corner sign-off.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def prepare(root, output):
    user = root / 'src/fpga/core/core_constraints.sdc'
    apf = root / 'src/fpga/apf/apf_constraints.sdc'
    lines = user.read_text().splitlines()
    removed = [line for line in lines if line.lstrip().startswith('set_multicycle_path ')]
    if not removed:
        raise RuntimeError('No legacy multicycle constraints found; reconcile candidate inputs.')
    filtered = '\n'.join(line for line in lines if line not in removed) + '\n'
    strict = output / 'strict-user.sdc'
    strict.write_text(filtered)
    original = 'read_sdc "core/core_constraints.sdc"'
    base = apf.read_text()
    if base.count(original) != 1:
        raise RuntimeError('Expected exactly one APF user-SDC load.')
    (output / 'strict-apf.sdc').write_text(base.replace(original, f'read_sdc "{strict}"'))
    (output / 'removed-multicycles.txt').write_text('\n'.join(removed) + '\n')
    record = {'removedCount': len(removed), 'removed': removed,
              'sourceSHA256': {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in [user, apf]}}
    (output / 'inputs.json').write_text(json.dumps(record, indent=2) + '\n')
    # report_timing scopes inspect actual exceptions' source/destination matches.
    script = '''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
set output "OUTPUT"
foreach mode {baseline strict} {
    create_timing_netlist
    if {$mode eq "baseline"} { read_sdc } else { read_sdc "$output/strict-apf.sdc" }
    update_timing_netlist
    set dir "$output/$mode"
    file mkdir $dir
    report_clocks -file "$dir/clocks.rpt"
    report_sdc -file "$dir/constraints.rpt"
    check_timing -file "$dir/coverage.rpt"
    report_timing -setup -npaths 20 -detail full_path -file "$dir/setup.rpt"
    report_timing -hold -npaths 20 -detail full_path -file "$dir/hold.rpt"
    report_timing -recovery -npaths 20 -detail full_path -file "$dir/recovery.rpt"
    report_timing -removal -npaths 20 -detail full_path -file "$dir/removal.rpt"
    set scopes [list \\
        [list cpu_from from {ic|cpu|*}] \\
        [list cpu_to to {ic|cpu|*}] \\
        [list tape_from from {ic|tape|*}] \\
        [list turbosound_to to {ic|turbosound|*}] \\
        [list saa1099_to to {ic|saa1099|*}]]
    foreach scope $scopes {
        lassign $scope label direction pattern
        set nodes [get_registers $pattern]
        set count [get_collection_size $nodes]
        puts "SPECTRUMDECK_SCOPE $mode $label $count"
        if {$count == 0} { error "Empty timing scope: $pattern" }
        report_timing -setup -$direction $nodes -npaths 10 -detail full_path -file "$dir/$label-setup.rpt"
        report_timing -hold -$direction $nodes -npaths 10 -detail full_path -file "$dir/$label-hold.rpt"
    }
    delete_timing_netlist
}
project_close
'''.replace('OUTPUT', str(output))
    (output / 'compare.tcl').write_text(script)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-root', type=Path, default=ROOT)
    parser.add_argument('--quartus-bin', type=Path)
    parser.add_argument('--wait-for-flow', action='store_true')
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    root = args.candidate_root.resolve()
    output = root / 'build/strict-timing-audit'
    output.mkdir(parents=True, exist_ok=True)
    status_path = output / 'status.json'
    status = {'state': 'preparing', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'qualification': 'diagnostic comparison; default corner; retained false paths and I/O gaps still require review'}
    def save():
        temporary = status_path.with_suffix('.tmp')
        temporary.write_text(json.dumps(status, indent=2) + '\n')
        temporary.replace(status_path)
    save()
    try:
        status['inputs'] = prepare(root, output)
        if args.prepare_only:
            status['state'] = 'prepared'
            return
        if not args.quartus_bin:
            raise RuntimeError('--quartus-bin is required to run TimeQuest')
        path = root / 'build/quartus/candidate-flow-status.json'
        status['state'] = 'waiting-for-candidate'
        save()
        while True:
            try:
                flow = json.loads(path.read_text())
            except json.JSONDecodeError:
                # The original driver writes in place. Retry a partial write.
                time.sleep(2)
                continue
            if flow['state'] != 'running':
                if 'sta' not in flow.get('completedStages', []):
                    raise RuntimeError('Candidate did not complete standard timing analysis: ' + str(flow))
                break
            if not args.wait_for_flow:
                raise RuntimeError('Candidate still running; use --wait-for-flow or run after completion.')
            time.sleep(20)
        status['state'] = 'running'
        save()
        with (output / 'timequest.log').open('w') as log:
            subprocess.run([str(args.quartus_bin / 'quartus_sta'), '-t', str(output / 'compare.tcl')],
                           cwd=root / 'src/fpga', stdout=log, stderr=subprocess.STDOUT, check=True)
        for rel, sha in status['inputs']['sourceSHA256'].items():
            if hashlib.sha256((root / rel).read_bytes()).hexdigest() != sha:
                raise RuntimeError('Candidate SDC changed during audit: ' + rel)
        status['state'] = 'completed'
    except Exception as error:
        status.update(state='failed', error=str(error))
        raise
    finally:
        status['updatedAtUTC'] = datetime.now(timezone.utc).isoformat()
        save()


if __name__ == '__main__':
    main()
