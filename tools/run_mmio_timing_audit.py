#!/usr/bin/env python3
"""Compare scoped MMIO paths on a fitted predecessor at all four corners.

Reports are diagnostic. Read source/QSF/database without rebuilding; write only
into a new explicit output directory. Serialize after a supplied job status.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time


def prepare(root, output):
    files = [root / name for name in [
        'src/fpga/core/core_top.sv', 'src/fpga/core/core_constraints.sdc',
        'src/fpga/apf/apf_constraints.sdc', 'src/fpga/ap_core.qsf',
        'src/firmware/firmware.hex', 'src/fpga/output_files/ap_core.fit.summary']]
    hashes = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    user = files[1].read_text().splitlines()
    removed = [line for line in user if line.lstrip().startswith('set_multicycle_path ')]
    (output / 'strict-user.sdc').write_text('\n'.join(line for line in user if line not in removed) + '\n')
    apf = files[2].read_text()
    needle = 'read_sdc "core/core_constraints.sdc"'
    if apf.count(needle) != 1:
        raise RuntimeError('Expected exactly one APF user constraint include')
    (output / 'strict-apf.sdc').write_text(apf.replace(needle, f'read_sdc "{output / "strict-user.sdc"}"'))
    (output / 'removed-multicycles.txt').write_text('\n'.join(removed) + '\n')
    script = '''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
set output "OUTPUT"
foreach mode {baseline strict} {
    create_timing_netlist
    if {$mode eq "baseline"} { read_sdc } else { read_sdc "$output/strict-apf.sdc" }
    set cpu [get_registers {ic|u_cpu|*}]
    if {[get_collection_size $cpu] == 0} { error "Missing PicoRV32 destinations" }
    set scopes [list \
        [list disk765 {ic|u765|sd_lba*}] \
        [list disk1793 {ic|wd1793|scan_addr* ic|wd1793|buff_a* ic|wd1793|sd_block* ic|wd1793|scan_active*}] \
        [list virtual_sd {ic|sd_card|sd_lba*}] \
        [list speed {ic|speed_req*}]]
    foreach model {fast slow} {
        foreach temperature {0 85} {
            set_operating_conditions -model $model -temperature $temperature -voltage 1100
            update_timing_netlist
            set dir "$output/$mode/$model-1100mV-${temperature}C"
            file mkdir $dir
            foreach scope $scopes {
                lassign $scope label pattern
                set source [get_registers $pattern]
                set count [get_collection_size $source]
                puts "SPECTRUMDECK_MMIO_SCOPE $mode $model $temperature $label $count"
                if {$count == 0} { error "Missing MMIO source: $pattern" }
                foreach check {setup hold} {
                    report_timing -$check -from $source -to $cpu -npaths 10 -detail full_path -file "$dir/$label-$check.rpt"
                }
            }
            report_sdc -file "$dir/constraints.rpt"
            check_timing -file "$dir/coverage.rpt"
        }
    }
    delete_timing_netlist
}
project_close
'''.replace('OUTPUT', str(output))
    (output / 'audit.tcl').write_text(script)
    return hashes, len(removed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--quartus-bin', type=Path)
    parser.add_argument('--wait-for-status', type=Path)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    root, output = args.candidate_root.resolve(), args.output.resolve()
    if output == root or root in output.parents:
        raise SystemExit('Use a new output directory outside the immutable candidate')
    output.mkdir(parents=True, exist_ok=False)
    status = {'state': 'preparing', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'candidateRoot': str(root), 'output': str(output),
              'qualification': 'Scoped fitted predecessor diagnostics, not current candidate or full timing qualification'}

    def save():
        status['updatedAtUTC'] = datetime.now(timezone.utc).isoformat()
        temp = output / 'status.tmp'
        temp.write_text(json.dumps(status, indent=2) + '\n')
        temp.replace(output / 'status.json')

    try:
        hashes, removed = prepare(root, output)
        status.update(sourceSHA256=hashes, strictRemovedMulticycleLines=removed)
        if args.prepare_only:
            status['state'] = 'prepared'
            return
        if not args.quartus_bin:
            raise RuntimeError('--quartus-bin required for execution')
        if args.wait_for_status:
            status['state'] = 'waiting-for-synthesis-queue'
            save()
            while True:
                dependency = json.loads(args.wait_for_status.read_text())
                if dependency['state'] == 'completed':
                    break
                if dependency['state'] == 'failed':
                    raise RuntimeError('Dependency failed: ' + str(dependency.get('error')))
                time.sleep(20)
        status['state'] = 'running'
        save()
        with (output / 'timequest.log').open('w') as log:
            subprocess.run([str(args.quartus_bin / 'quartus_sta'), '-t', str(output / 'audit.tcl')],
                           cwd=root / 'src/fpga', stdout=log, stderr=subprocess.STDOUT, check=True)
        for name, digest in hashes.items():
            if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
                raise RuntimeError('Fitted predecessor input changed: ' + name)
        status['state'] = 'completed'
    except Exception as error:
        status.update(state='failed', error=str(error))
        raise
    finally:
        save()


if __name__ == '__main__':
    main()
