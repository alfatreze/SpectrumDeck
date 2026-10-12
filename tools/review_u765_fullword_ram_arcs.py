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
create_timing_netlist -post_map
read_sdc "OUTPUT/strict-apf.sdc"
set inputs [get_registers {ic|u765|image_track_offsets_rtl_0|auto_generated|*~porta_datain_reg0}]
set ram [get_registers {ic|u765|image_track_offsets_rtl_0|auto_generated|*}]
set head [get_registers {ic|u765|hds}]
if {[get_collection_size $inputs]!=17 || [get_collection_size $ram]!=51 || [get_collection_size $head]!=1} {error "Changed actual 17 data /51 RAM proxies /1 head inventory"}
foreach_in_collection reg $ram {puts "RAM_REGISTER [get_register_info -name $reg]"}
set pin_count 0
foreach_in_collection pin [get_pins -hierarchical *] {
 set pname [get_pin_info -name $pin]
 if {[string match {*image_track_offsets*} $pname]} {puts "RAM_PIN $pname"; incr pin_count}
}
if {$pin_count==0} {error "Missing actual RAM pins in complete pin inventory"}
foreach model {slow fast} {
 foreach temperature {0 85} {
  set_operating_conditions -model $model -temperature $temperature -voltage 1100
  update_timing_netlist
  set dir "OUTPUT/strict/$model-1100mV-${temperature}C"
  file mkdir $dir
  foreach check {setup hold} {
   report_timing -$check -to $inputs -npaths 40 -detail full_path -file "$dir/write-first-capture-$check.rpt"
   report_timing -$check -from $ram -to $head -npaths 40 -detail full_path -file "$dir/ram-proxy-head-$check.rpt"
  }
 }
}
delete_timing_netlist
project_close
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-root', type=Path, required=True)
    parser.add_argument('--quartus-bin', type=Path, required=True)
    parser.add_argument('--reference-qsf', type=Path, required=True)
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--output-arcs', action='store_true', help='Report complete paths through actual RAM dataout pins, retaining launch and capture edges')
    parser.add_argument('--cpu-data-proposal', action='store_true', help='Diagnose only narrow IR/MCycle data pairs in a separate analyzer session; never adopt them')
    parser.add_argument('--fitted', action='store_true', help='Use the completed fitted database and separate outputs after original four-corner audits')
    args = parser.parse_args()
    if args.cpu_data_proposal:raise RuntimeError('Head analyzer does not change CPU constraints')
    root = args.candidate_root.resolve()
    name = 'u765-fullword-ram-output-review' if args.output_arcs else 'u765-fullword-ram-arc-hierarchical-review'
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
    if args.output_arcs:
        text = text.replace('foreach model {slow fast}', r'''set outputs [get_pins -compatibility_mode {*image_track_offsets_rtl_0*portadataout*}]
set tag_output [get_pins {ic|u765|image_track_offsets_rtl_0|auto_generated|ram_block1a16|portadataout[0]}]
set enables [get_registers {ic|u765|image_track_offsets_rtl_0|auto_generated|*~porta_we_reg}]
set addresses [get_registers {ic|u765|image_track_offsets_rtl_0|auto_generated|*~porta_address_reg0}]
set fdc [get_registers {ic|u765|*}]
if {[get_collection_size $outputs]!=17 || [get_collection_size $tag_output]!=1 || [get_collection_size $enables]!=17 || [get_collection_size $addresses]!=17} {error "Changed actual RAM output/tag/control scopes"}
foreach_in_collection pin $outputs {puts "RAM_OUTPUT_PIN [get_pin_info -name $pin]"}
foreach model {slow fast}''')
        text = text.replace('   report_timing -$check -from $ram -to $head -npaths 40 -detail full_path -file "$dir/ram-proxy-head-$check.rpt"', r'''   report_timing -$check -through $tag_output -to $head -npaths 40 -detail full_path -file "$dir/ram-tag-through-head-$check.rpt"
   report_timing -$check -through $outputs -to $fdc -npaths 60 -detail full_path -file "$dir/ram-output-through-fdc-$check.rpt"
   report_timing -$check -to $enables -npaths 40 -detail full_path -file "$dir/write-enable-first-capture-$check.rpt"
   report_timing -$check -to $addresses -npaths 40 -detail full_path -file "$dir/address-first-capture-$check.rpt"''')
    script.write_text(text.replace('OUTPUT', str(out)))
    record = {'state': 'prepared', 'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'inputSHA256': actual, 'qsfMetadataChanges': delta, 'strictInputs': strict,
              'scriptSHA256': sha(script), 'driverSHA256': sha(Path(__file__)),
              'database': 'fitted' if args.fitted else 'post-map',
              'qualification': (('Fitted' if args.fitted else 'Unplaced') + (' CPU data-only proposal; IR→F/IncDecZ and MCycle→F two-cycle setup/one-cycle hold only in this analyzer session. No production adoption or deployment.' if args.cpu_data_proposal else ' ordinary RAM write first-capture timing and actual pin inventory; RAM proxy-to-head reports require separate output-arc review. No exceptions applied.'))}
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
