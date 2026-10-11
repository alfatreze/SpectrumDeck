#!/usr/bin/env python3
"""Inspect fitted endpoints at the reported worst setup/hold corners.

Wait for the strict audit to finish so timing-netlist jobs run sequentially.
This reads the existing candidate database; it does not build or qualify it.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-root', type=Path, required=True)
    parser.add_argument('--quartus-bin', type=Path, required=True)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    root = args.candidate_root.resolve()
    output = root / 'build/corner-timing-audit'
    output.mkdir(parents=True, exist_ok=True)
    inputs = [root / p for p in ['src/fpga/core/core_constraints.sdc',
                                 'src/fpga/apf/apf_constraints.sdc']]
    hashes = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in inputs}
    status = {'state': 'preparing', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'sourceSHA256': hashes, 'qualification': 'endpoint diagnostics; no assembly/deployment'}
    path = output / 'status.json'

    def save():
        status['updatedAtUTC'] = datetime.now(timezone.utc).isoformat()
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(status, indent=2) + '\n')
        tmp.replace(path)

    script = '''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
create_timing_netlist
read_sdc
foreach model {slow fast} {
    set_operating_conditions -model $model -temperature 0 -voltage 1100
    update_timing_netlist
    set dir "OUTPUT/$model-1100mV-0C"
    file mkdir $dir
    foreach check {setup hold recovery removal} {
        report_timing -$check -npaths 20 -detail full_path -file "$dir/$check.rpt"
    }
    foreach box {command_box status_box} {
        set source [get_registers "ic|icb|transfer|$box|held_data*"]
        set target [get_registers "ic|icb|transfer|$box|dst_data*"]
        if {[get_collection_size $source] == 0 || [get_collection_size $target] == 0} {
            error "Missing mailbox endpoints: $box"
        }
        foreach check {setup hold} {
            report_timing -$check -from $source -to $target -npaths 10 -detail full_path -file "$dir/$box-$check.rpt"
        }
    }
    check_timing -file "$dir/coverage.rpt"
}
delete_timing_netlist
project_close
'''.replace('OUTPUT', str(output))
    (output / 'audit.tcl').write_text(script)
    try:
        if args.prepare_only:
            status['state'] = 'prepared'
            return
        status['state'] = 'waiting-for-strict-audit'
        save()
        while True:
            dependency = json.loads((root / 'build/strict-timing-audit/status.json').read_text())
            if dependency['state'] == 'completed':
                break
            if dependency['state'] == 'failed':
                raise RuntimeError('Strict audit failed: ' + str(dependency.get('error')))
            time.sleep(20)
        status['state'] = 'running'
        save()
        with (output / 'timequest.log').open('w') as log:
            subprocess.run([str(args.quartus_bin / 'quartus_sta'), '-t', str(output / 'audit.tcl')],
                           cwd=root / 'src/fpga', stdout=log, stderr=subprocess.STDOUT, check=True)
        for p in inputs:
            if hashlib.sha256(p.read_bytes()).hexdigest() != hashes[str(p.relative_to(root))]:
                raise RuntimeError('Candidate constraints changed during audit')
        status['state'] = 'completed'
    except Exception as error:
        status.update(state='failed', error=str(error))
        raise
    finally:
        save()


if __name__ == '__main__':
    main()
