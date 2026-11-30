#!/usr/bin/env python3
"""Compare strict post-map timing with two proposed data-pin-only multicycles."""
import argparse,hashlib,importlib.util,json,subprocess
from datetime import datetime,timezone
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--candidate-root',type=Path,required=True);p.add_argument('--quartus-bin',type=Path,required=True);p.add_argument('--recovery',action='store_true',help='Write recovery outputs separately, preserving failed reports');a=p.parse_args();root=a.candidate_root.resolve();out=root/('build/enabled-data-map-review-recovery' if a.recovery else 'build/enabled-data-map-review');out.mkdir(parents=True,exist_ok=True)
    record={'state':'running','startedAtUTC':datetime.now(timezone.utc).isoformat(),'qualification':'default-corner post-map estimates; proposed exceptions only; retained false paths and I/O gaps'}
    def save():(out/'status.json').write_text(json.dumps(record,indent=2)+'\n')
    save()
    try:
        manifest=json.loads((root/'build/quartus-input-manifest.json').read_text())['sourceSHA256'];before={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in manifest}
        changed=[p for p in before if before[p]!=manifest[p]]
        if any(p!='src/fpga/ap_core.qsf' for p in changed):raise RuntimeError('Unexpected candidate input changes: '+str(changed))
        record['inputHashesBefore']=before
        spec=importlib.util.spec_from_file_location('strict_helper',root/'tools/run_strict_timing_audit.py');helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper);record['strictInputs']=helper.prepare(root,out)
        index_stage='seek_index' in (root/'src/fpga/core/tape.sv').read_text()
        record['indexStagePresent']=index_stage
        script=r'''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
set output "OUTPUT"
foreach mode {strict proposed} {
 create_timing_netlist -post_map
 read_sdc "$output/strict-apf.sdc"
 set cycles [get_registers {ic|cpu|u0|MCycle[*]}]
 set flags [get_pins {ic|cpu|u0|F[*]|d}]
 set bytes [get_registers {ic|u765|i_bytes_to_read*}]
 set seek [get_pins {ic|u765|i_seek_pos*|d}]
 foreach {label nodes expected} [list cycles $cycles 3 flags $flags 8 bytes $bytes 16 seek $seek 32] {
  puts "ENABLED_COLLECTION $mode $label [get_collection_size $nodes]"
  if {[get_collection_size $nodes]!=$expected} {error "Unexpected $label collection"}
 }
 foreach_in_collection pin $flags {puts "CPU_FLAG_DATA_PIN [get_pin_info -name $pin]"}
 foreach_in_collection pin $seek {puts "DISK_SEEK_DATA_PIN [get_pin_info -name $pin]"}
 if {$mode eq "proposed"} {
  set_multicycle_path 2 -setup -from $cycles -to $flags
  set_multicycle_path 1 -hold -from $cycles -to $flags
  set_multicycle_path 2 -setup -from $bytes -to $seek
  set_multicycle_path 1 -hold -from $bytes -to $seek
 }
 update_timing_netlist
 set dir "$output/$mode"
 file mkdir $dir
 report_sdc -file "$dir/constraints.rpt"
 check_timing -file "$dir/coverage.rpt"
 foreach check {setup hold recovery removal} {report_timing -$check -npaths 20 -detail full_path -file "$dir/global-$check.rpt"}
 set lookup [get_registers {ic|tape|tape|seek_remaining*}]
 INDEX_COLLECTION
 set address [get_registers {ic|tape|tape|addr*}]
 set cpu_release [get_registers "ic|cpu_functional_release|release_pipe\[2\]"]
 foreach check {setup hold} {
  report_timing -$check -from $cycles -to $flags -npaths 20 -detail full_path -file "$dir/cpu-flags-$check.rpt"
  report_timing -$check -from $bytes -to $seek -npaths 20 -detail full_path -file "$dir/disk-seek-$check.rpt"
  report_timing -$check -to $lookup -npaths 20 -detail full_path -file "$dir/tape-lookup-$check.rpt"
  INDEX_REPORT
  report_timing -$check -from $lookup -to $address -npaths 20 -detail full_path -file "$dir/tape-arithmetic-$check.rpt"
 }
 foreach check {recovery removal} {report_timing -$check -from $cpu_release -to [get_registers {ic|cpu|*}] -npaths 20 -detail full_path -file "$dir/cpu-reset-$check.rpt"}
 delete_timing_netlist
}
project_close
'''.replace('OUTPUT',str(out)).replace('INDEX_COLLECTION', '''set index_regs [get_registers {ic|tape|tape|seek_index*}]
 puts "ENABLED_COLLECTION $mode tape-index [get_collection_size $index_regs]"
 if {[get_collection_size $index_regs]!=5} {error "Unexpected tape index collection"}''' if index_stage else '').replace('INDEX_REPORT', 'report_timing -$check -to $index_regs -npaths 20 -detail full_path -file "$dir/tape-index-$check.rpt"' if index_stage else '');tcl=out/'review.tcl';tcl.write_text(script)
        with (out/'timequest.log').open('w') as log:subprocess.run([str(a.quartus_bin/'quartus_sta'),'-t',str(tcl)],cwd=root/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
        after={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in manifest}
        if before!=after:raise RuntimeError('Candidate changed during audit')
        record['unchangedInputs']=len(after);record['reportSHA256']={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file() and p.name!='status.json'};record['state']='completed'
    except Exception as exc:record.update(state='failed',error=str(exc));raise
    finally:record['updatedAtUTC']=datetime.now(timezone.utc).isoformat();save()
if __name__=='__main__':main()
