#!/usr/bin/env python3
"""Read-only post-map clock-edge inventory and baseline/strict corner diagnostics."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from run_fitted_endpoint_audit import TCL


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-root', type=Path, required=True)
    parser.add_argument('--quartus-bin', type=Path, required=True)
    parser.add_argument('--osd', action='store_true', help='Include new CPU-owned OSD adapter endpoints')
    parser.add_argument('--instruction-bus-review', action='store_true', help='Use the verified instruction-bus review strict inputs instead of the older enabled-data review')
    args = parser.parse_args()
    root = args.candidate_root.resolve()
    out = root / 'build/supervisor-map-endpoint-review'
    if out.exists():
        raise RuntimeError('Preserve existing diagnostic output')
    flow = json.loads((root / 'build/quartus/candidate-flow-status.json').read_text())
    if flow['state'] != 'completed' or flow['scope'] != 'map-only':
        raise RuntimeError('Completed mapped candidate required')
    strict_dir = root / ('build/instruction-bus-map-review' if args.instruction_bus_review else 'build/enabled-data-map-review')
    strict_status = json.loads((strict_dir / 'status.json').read_text())
    if strict_status['state'] != 'completed':
        raise RuntimeError('Completed strict-input preparation required')
    expected = strict_status['inputSHA256' if args.instruction_bus_review else 'inputHashesBefore']

    def verify():
        actual = {name: sha(root / name) for name in expected}
        if actual != expected:
            raise RuntimeError('Frozen mapped inputs changed')
        return actual

    verify()
    out.mkdir()
    script = TCL.replace(' create_timing_netlist\n', ' create_timing_netlist -post_map\n')
    assert script != TCL
    old = '[list cpu $cpu sound $sound supervisor $supervisor]'
    assert script.count(old) == 2
    script = script.replace(old, '[list cpu $cpu sound $sound supervisor $supervisor saa $saa saa_bus $saa_bus]')
    anchor = ' set supervisor [get_registers {ic|u_cpu|*}]\n'
    assert script.count(anchor) == 1
    script = script.replace(anchor, anchor + ' set saa [get_registers {ic|saa1099|*}]\n set saa_bus [get_registers {ic|saa_write_port|local_*}]\n')
    if args.osd:
        collections = '[list cpu $cpu sound $sound supervisor $supervisor saa $saa saa_bus $saa_bus]'
        assert script.count(collections) == 2
        script = script.replace(collections, collections[:-1] + ' osd $osd]')
        anchor_osd = ' set supervisor [get_registers {ic|u_cpu|*}]\n'
        script = script.replace(anchor_osd, anchor_osd + ' set osd [get_registers {ic|osd_cpu_port|*}]\n')
    inventory = '''
   if {$mode eq "baseline" && $model eq "slow" && $temperature == 0} {
    set stream [open "OUTPUT/register-clock-edges.txt" w]
    set count 0
    foreach_in_collection reg [all_registers] {
     incr count
     set name [get_register_info -name $reg]
     set edges [get_register_info -clock_edges $reg]
     puts $stream [list REGISTER $name CLOCK_EDGE_COUNT [llength $edges]]
     foreach edge $edges {
      set source [get_edge_info -src $edge]
      set target [get_edge_info -dst $edge]
      puts $stream [list CLOCK_EDGE $name [get_node_info -name $source] [get_node_info -name $target]]
     }
    }
    puts $stream [list REGISTER_TOTAL $count]
    close $stream
    if {$count == 0} {error "Empty mapped register inventory"}
   }
'''
    anchor = '   file mkdir $dir\n'
    assert script.count(anchor) == 1
    script = script.replace(anchor, anchor + inventory)
    script = script.replace('STRICT', str(strict_dir / 'strict-apf.sdc')).replace('OUTPUT', str(out))
    tcl = out / 'audit.tcl'
    tcl.write_text(script)
    record = {'state': 'running', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'inputSHA256': expected, 'scriptSHA256': sha(tcl), 'driverSHA256': sha(Path(__file__)),
              'qualification': 'Unplaced baseline/strict four-corner endpoint and clock-edge diagnostics; no exception adoption, fit or timing acceptance'}

    def save():
        tmp = out / 'status.tmp'
        tmp.write_text(json.dumps(record, indent=2) + '\n')
        tmp.replace(out / 'status.json')

    save()
    try:
        with (out / 'audit.log').open('w') as log:
            subprocess.run([str(args.quartus_bin / 'quartus_sta'), '-t', str(tcl)],
                           cwd=root / 'src/fpga', stdout=log, stderr=subprocess.STDOUT, check=True)
        verify()
        record.update(state='completed', unchangedInputs=len(expected),
                      completedAtUTC=datetime.now(timezone.utc).isoformat(),
                      reportSHA256={str(p.relative_to(root)): sha(p) for p in out.rglob('*')
                                    if p.is_file() and p.name not in ('status.json', 'status.tmp')})
        save()
    except Exception as error:
        record.update(state='failed', error=str(error), completedAtUTC=datetime.now(timezone.utc).isoformat())
        save()
        raise


if __name__ == '__main__':
    main()
