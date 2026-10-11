#!/usr/bin/env python3
"""Read-only four-corner CPU path diagnosis and narrow u765 data proposal.

The proposed multicycle exists only in this analyzer session. No source SDC,
fit, assembly or deployment is changed. Reset and all other paths stay timed.
"""
import argparse, hashlib, json, subprocess
from pathlib import Path
from datetime import datetime, timezone

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate-root',type=Path,required=True)
    p.add_argument('--quartus-bin',type=Path,required=True)
    a=p.parse_args();r=a.candidate_root.resolve();out=r/'build/fitted-enabled-endpoint-review'
    if out.exists():raise RuntimeError('Preserve earlier endpoint review')
    previous=json.loads((r/'build/resource-fit-review-recovery/status.json').read_text())
    if previous['state']!='completed':raise RuntimeError('Four-corner recovery incomplete')
    hashes=previous['inputSHA256']
    def verify():
        for n,h in hashes.items():
            if sha(r/n)!=h:raise RuntimeError('Frozen input drift: '+n)
    verify();out.mkdir()
    status={'state':'running','startedAtUTC':datetime.now(timezone.utc).isoformat(),
            'inputSHA256':hashes,'driverSHA256':sha(Path(__file__)),
            'qualification':'Fitted strict diagnostics plus proposed byte-count-to-seek DATA pins only; no adopted exception or full closure'}
    def save():(out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
    save()
    script=r'''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
foreach mode {strict proposed-disk-data} {
 create_timing_netlist
 read_sdc "STRICT_SDC"
 set bytes [get_registers {ic|u765|i_bytes_to_read*}]
 set seek [get_pins {ic|u765|i_seek_pos*|d}]
 set ir [get_registers {ic|cpu|u0|IR[*]}]
 set flags [get_pins {ic|cpu|u0|F[*]|d}]
 set incdec [get_registers {ic|cpu|u0|IncDecZ*}]
 if {[get_collection_size $bytes]!=16 || [get_collection_size $seek]!=32} {error "Unexpected fitted disk data scope"}
 foreach {name nodes} [list ir $ir flags $flags incdec $incdec] {
  if {[get_collection_size $nodes]==0} {error "Missing fitted CPU scope: $name"}
  puts "FITTED_COLLECTION $mode $name [get_collection_size $nodes]"
 }
 foreach_in_collection n $bytes {puts "FITTED_DISK_SOURCE [get_register_info -name $n]"}
 foreach_in_collection n $seek {puts "FITTED_DISK_DATA_PIN [get_pin_info -name $n]"}
 if {$mode eq "proposed-disk-data"} {
  set_multicycle_path 2 -setup -from $bytes -to $seek
  set_multicycle_path 1 -hold -from $bytes -to $seek
 }
 foreach model {slow fast} {
  foreach temperature {0 85} {
   set_operating_conditions -model $model -temperature $temperature -voltage 1100
   update_timing_netlist
   set dir "OUTPUT/$mode/$model-1100mV-${temperature}C"
   file mkdir $dir
   report_sdc -file "$dir/constraints.rpt"
   check_timing -file "$dir/coverage.rpt"
   foreach check {setup hold} {
    report_timing -$check -from $bytes -to $seek -npaths 20 -detail full_path -file "$dir/disk-data-$check.rpt"
    report_timing -$check -from $ir -to $flags -npaths 20 -detail full_path -file "$dir/ir-flags-$check.rpt"
    report_timing -$check -from $ir -to $incdec -npaths 20 -detail full_path -file "$dir/ir-incdec-$check.rpt"
    report_timing -$check -npaths 20 -detail full_path -file "$dir/global-$check.rpt"
   }
   foreach check {recovery removal} {
    report_timing -$check -npaths 20 -detail full_path -file "$dir/global-$check.rpt"
   }
  }
 }
 delete_timing_netlist
}
project_close
'''.replace('STRICT_SDC',str(r/'build/resource-fit-review/strict-inputs/strict-apf.sdc')).replace('OUTPUT',str(out))
    path=out/'audit.tcl';path.write_text(script);status['scriptSHA256']=sha(path);save()
    try:
        with (out/'audit.log').open('w') as log:
            subprocess.run([str(a.quartus_bin/'quartus_sta'),'-t',str(path)],cwd=r/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
        verify();status.update(state='completed',completedAtUTC=datetime.now(timezone.utc).isoformat(),
            reportSHA256={str(f.relative_to(r)):sha(f) for f in out.rglob('*') if f.is_file() and f.name!='status.json'});save()
    except Exception as e:status.update(state='failed',error=str(e));save();raise

if __name__=='__main__':main()
