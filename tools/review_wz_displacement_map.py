#!/usr/bin/env python3
"""Read-only mapped instruction/peripheral cones in three constraint modes.

No CPU proposal is applied. Missing/changed collections fail rather than
silently yielding reassuring empty reports. Report completion is not signoff.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from run_strict_timing_audit import prepare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


TCL = r'''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
foreach mode {baseline strict qualified-disk-data} {
 create_timing_netlist -post_map
 if {$mode eq "baseline"} {read_sdc} elseif {$mode eq "strict"} {
  read_sdc "OUTPUT/strict-apf.sdc"
 } else {read_sdc "OUTPUT/qualified-apf.sdc"}
 set cpu [get_registers {ic|cpu|*}]
 set gs [get_registers {ic|gs|cpu|*}]
 set psg [get_registers {ic|turbosound|*|u_psg|*}]
 set returns [get_registers {ic|turbosound|*|psg_read_return[*]}]
 if {[get_collection_size $returns]!=16} {error "Changed PSG return register scope"}
 foreach_in_collection reg $returns {
  puts "PSG_RETURN_NODE [get_register_info -name $reg]"
  foreach edge [get_register_info -clock_edges $reg] {puts "PSG_RETURN_CLOCK_PIN [get_node_info -name [get_edge_info -src $edge]]"}
 }
 set di [get_pins {ic|cpu|DI_Reg[*]|d}]
 set di_regs [get_registers {ic|cpu|DI_Reg[*]}]
 set ir [get_pins {ic|cpu|u0|IR[*]|d}]
 set wz [get_pins {ic|cpu|u0|WZ[*]|d}]
 set pc_data [get_pins {ic|cpu|u0|PC[*]|d}]
 if {[get_collection_size $pc_data]!=16} {error "Changed PC data scope"}
 set cycles [get_registers {ic|cpu|u0|MCycle[*]}]
 set flags [get_pins {ic|cpu|u0|F[*]|d}]
 set ir_regs [get_registers {ic|cpu|u0|IR[*]}]
 set bytes [get_registers {ic|u765|i_bytes_to_read*}]
 set seek [get_pins {ic|u765|i_seek_pos*|d}]
 foreach {name nodes expected} [list di $di 8 di_regs $di_regs 8 ir $ir 8 wz $wz 16 cycles $cycles 3 flags $flags 8 ir_regs $ir_regs 8 bytes $bytes 16 seek $seek 32] {
  puts "INSTRUCTION_COLLECTION $mode $name [get_collection_size $nodes]"
  if {[get_collection_size $nodes]!=$expected} {error "Changed instruction scope: $name"}
 }
 foreach {name nodes} [list cpu $cpu gs $gs psg $psg] {
  puts "INSTRUCTION_COLLECTION $mode $name [get_collection_size $nodes]"
  if {[get_collection_size $nodes]==0} {error "Missing mapped scope: $name"}
 }
 foreach_in_collection pin $di {puts "DI_DATA_PIN [get_pin_info -name $pin]"}
 foreach model {slow fast} {
  foreach temperature {0 85} {
   set_operating_conditions -model $model -temperature $temperature -voltage 1100
   update_timing_netlist
   set dir "OUTPUT/$mode/$model-1100mV-${temperature}C"
   file mkdir $dir
   report_clocks -file "$dir/clocks.rpt"
   report_sdc -file "$dir/constraints.rpt"
   check_timing -file "$dir/coverage.rpt"
   foreach check {setup hold} {
    foreach {name target} [list di $di ir $ir wz $wz] {
     report_timing -$check -from $psg -to $target -npaths 30 -detail full_path -file "$dir/psg-$name-$check.rpt"
     report_timing -$check -to $target -npaths 30 -detail full_path -file "$dir/all-$name-$check.rpt"
    }
    report_timing -$check -from $psg -to $returns -npaths 40 -detail full_path -file "$dir/psg-first-capture-$check.rpt"
    report_timing -$check -from $returns -to $di -npaths 40 -detail full_path -file "$dir/psg-return-di-$check.rpt"
    report_timing -$check -from $di_regs -to $wz -npaths 40 -detail full_path -file "$dir/di-wz-$check.rpt"
    report_timing -$check -from $di_regs -to $pc_data -npaths 40 -detail full_path -file "$dir/di-pc-$check.rpt"
    report_timing -$check -from $di_regs -to $cpu -npaths 30 -detail full_path -file "$dir/latched-data-cpu-$check.rpt"
    report_timing -$check -from $ir_regs -to $flags -npaths 20 -detail full_path -file "$dir/ir-flags-$check.rpt"
    report_timing -$check -from $cycles -to $flags -npaths 20 -detail full_path -file "$dir/cycle-flags-$check.rpt"
    report_timing -$check -from $bytes -to $seek -npaths 20 -detail full_path -file "$dir/disk-data-$check.rpt"
    report_timing -$check -to $gs -npaths 20 -detail full_path -file "$dir/gs-input-$check.rpt"
    report_timing -$check -npaths 30 -detail full_path -file "$dir/global-$check.rpt"
   }
   foreach check {recovery removal} {report_timing -$check -npaths 20 -detail full_path -file "$dir/global-$check.rpt"}
  }
 }
 delete_timing_netlist
}
project_close
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-root', type=Path, required=True)
    parser.add_argument('--quartus-bin', type=Path, required=True)
    parser.add_argument('--reference-qsf', type=Path, required=True)
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--cpu-data-proposal', action='store_true', help='Diagnose only narrow IR/MCycle data pairs in a separate analyzer session; never adopt them')
    parser.add_argument('--fitted', action='store_true', help='Use the completed fitted database and separate outputs after original four-corner audits')
    args = parser.parse_args()
    root = args.candidate_root.resolve()
    name = 'wz-displacement-map-review'
    if args.fitted:
        name = name.replace('-map-', '-fitted-').replace('-proposal-', '-fitted-proposal-')
    out = root / 'build' / name
    if out.exists():
        raise RuntimeError('Preserve existing instruction audit')
    flow = json.loads((root / 'build/quartus/candidate-flow-status.json').read_text())
    if flow['state'] != 'completed' or flow['scope'] != 'map-only':
        raise RuntimeError('Completed map and generic clock gate required')
    if args.fitted:
        fitted = json.loads((root / 'build/resource-fit-review/status.json').read_text())
        if fitted['state'] != 'completed' or not {'fit', 'sta', 'baseline-all-corners', 'strict-all-corners'} <= set(fitted['completedStages']):
            raise RuntimeError('Completed fit and original four-corner audits required')
    expected = json.loads((root / 'build/quartus-input-manifest.json').read_text())['sourceSHA256']
    if len(expected) != 204:
        raise RuntimeError('Reconcile candidate input count')
    qsf = 'src/fpga/ap_core.qsf'
    if sha(args.reference_qsf) != expected[qsf]:
        raise RuntimeError('Reference QSF does not match frozen manifest')
    old, new = args.reference_qsf.read_text().splitlines(), (root / qsf).read_text().splitlines()
    delta = [(a, b) for a, b in zip(old, new) if a != b]
    if len(old) != len(new) or len(delta) > 1 or any('LAST_QUARTUS_VERSION' not in a or 'LAST_QUARTUS_VERSION' not in b for a, b in delta):
        raise RuntimeError('Unreviewed QSF changes')
    actual = {name: sha(root / name) for name in expected}
    if any(actual[name] != h for name, h in expected.items() if name != qsf):
        raise RuntimeError('Frozen input drift')
    out.mkdir()
    strict = prepare(root, out)
    marker = '# Candidate-only integration fragment'
    user = (root / 'src/fpga/core/core_constraints.sdc').read_text()
    if user.count(marker) != 1:
        raise RuntimeError('Missing qualified disk fragment')
    disk = marker + user.split(marker, 1)[1]
    commands = [line for line in disk.splitlines() if line.startswith('set_multicycle_path ')]
    if commands != ['set_multicycle_path 2 -setup -from $qualified_u765_bytes -to $qualified_u765_seek_data', 'set_multicycle_path 1 -hold -from $qualified_u765_bytes -to $qualified_u765_seek_data']:
        raise RuntimeError('Qualified disk commands changed')
    qualified = out / 'qualified-user.sdc'
    qualified.write_text((out / 'strict-user.sdc').read_text() + '\n' + disk)
    base = (out / 'strict-apf.sdc').read_text()
    (out / 'qualified-apf.sdc').write_text(base.replace(str(out / 'strict-user.sdc'), str(qualified)))
    script = out / 'audit.tcl'
    text = TCL.replace('create_timing_netlist -post_map', 'create_timing_netlist') if args.fitted else TCL
    if args.cpu_data_proposal:
        text = text.replace('foreach mode {baseline strict qualified-disk-data}', 'foreach mode {proposed-cpu-data}')
        anchor = ' foreach_in_collection pin $di {puts "DI_DATA_PIN [get_pin_info -name $pin]"}\n'
        if text.count(anchor) != 1:
            raise RuntimeError('CPU proposal anchor changed')
        text = text.replace(anchor, anchor + ''' set incdec [get_pins {ic|cpu|u0|IncDecZ*|d}]
 if {[get_collection_size $incdec]!=1} {error "Changed IncDecZ data scope"}
 foreach {source target} [list $ir_regs $flags $ir_regs $incdec $cycles $flags] {
  set_multicycle_path 2 -setup -from $source -to $target
  set_multicycle_path 1 -hold -from $source -to $target
 }
''')
        anchor = '    report_timing -$check -from $cycles -to $flags'
        if text.count(anchor) != 1:
            raise RuntimeError('CPU report anchor changed')
        text = text.replace(anchor, '    report_timing -$check -from $ir_regs -to $incdec -npaths 20 -detail full_path -file "$dir/ir-incdec-$check.rpt"\n' + anchor)
    script.write_text(text.replace('OUTPUT', str(out)))
    record = {'state': 'prepared', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'inputSHA256': actual, 'qsfMetadataChanges': delta, 'strictInputs': strict,
              'scriptSHA256': sha(script), 'driverSHA256': sha(Path(__file__)),
              'database': 'fitted' if args.fitted else 'post-map',
              'qualification': (('Fitted' if args.fitted else 'Unplaced') + (' CPU data-only proposal; IR→F/IncDecZ and MCycle→F two-cycle setup/one-cycle hold only in this analyzer session. No production adoption or deployment.' if args.cpu_data_proposal else ' diagnostics; zero reported PSG raw paths alone is not a complete combinational cone proof. No CPU exception or deployment.'))}
    def save():
        (out / 'status.json').write_text(json.dumps(record, indent=2) + '\n')
    save()
    if args.prepare_only:
        return
    try:
        record['state'] = 'running'
        save()
        with (out / 'audit.log').open('w') as log:
            subprocess.run([str(args.quartus_bin / 'quartus_sta'), '-t', str(script)], cwd=root / 'src/fpga', stdout=log, stderr=subprocess.STDOUT, check=True)
        if {name: sha(root / name) for name in actual} != actual:
            raise RuntimeError('Source drift during audit')
        record.update(state='completed', completedAtUTC=datetime.now(timezone.utc).isoformat(),
                      reportSHA256={str(p.relative_to(root)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'status.json'})
        save()
    except Exception as error:
        record.update(state='failed', error=str(error))
        save()
        raise


if __name__ == '__main__':
    main()
