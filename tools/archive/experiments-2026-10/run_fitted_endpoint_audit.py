#!/usr/bin/env python3
"""Read-only supplemental fitted timing; no new constraints, fit or assembly."""
import argparse, hashlib, json, subprocess
from datetime import datetime, timezone
from pathlib import Path

TCL = r'''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
foreach mode {baseline strict} {
 create_timing_netlist
 if {$mode eq "baseline"} {read_sdc} else {read_sdc "STRICT"}
 set cpu [get_registers {ic|cpu|*}]
 set sound [get_registers {ic|turbosound|*}]
 set supervisor [get_registers {ic|u_cpu|*}]
 foreach {name nodes} [list cpu $cpu sound $sound supervisor $supervisor] {
  puts "ENDPOINT_COLLECTION $mode $name [get_collection_size $nodes]"
  if {[get_collection_size $nodes] == 0} {error "Missing $name endpoints"}
 }
 set cycles [get_registers {ic|cpu|u0|MCycle[*]}]
 set flags [get_pins {ic|cpu|u0|F[*]|d}]
 set bytes [get_registers {ic|u765|i_bytes_to_read*}]
 set seek [get_pins {ic|u765|i_seek_pos*|d}]
 foreach {name nodes expected} [list cycles $cycles 3 flags $flags 8 bytes $bytes 16 seek $seek 32] {
  puts "ENDPOINT_COLLECTION $mode $name [get_collection_size $nodes]"
  if {[get_collection_size $nodes] != $expected} {error "Unexpected $name endpoints"}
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
    foreach {name nodes} [list cpu $cpu sound $sound supervisor $supervisor] {
     report_timing -$check -from $nodes -npaths 20 -detail full_path -file "$dir/$name-output-$check.rpt"
     report_timing -$check -to $nodes -npaths 20 -detail full_path -file "$dir/$name-input-$check.rpt"
    }
    report_timing -$check -from $cycles -to $flags -npaths 20 -detail full_path -file "$dir/cpu-flags-$check.rpt"
    report_timing -$check -from $bytes -to $seek -npaths 20 -detail full_path -file "$dir/disk-seek-$check.rpt"
   }
  }
 }
 delete_timing_netlist
}
project_close
'''

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--candidate-root',type=Path,required=True)
 p.add_argument('--quartus-bin',type=Path,required=True)
 p.add_argument('--verified-inputs',type=Path,required=True)
 p.add_argument('--prepare-only',action='store_true')
 a=p.parse_args();root=a.candidate_root.resolve();out=root/'build/fitted-endpoint-review'
 if out.exists():raise RuntimeError('Preserve existing audit directory')
 expected=json.loads(a.verified_inputs.read_text())
 fitted=json.loads((root/'build/resource-fit-review/status.json').read_text())
 if fitted['state']!='completed' or fitted['inputSHA256']!=expected:raise RuntimeError('Completed verified fit audit required')
 def verify():
  actual={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in expected}
  if actual!=expected:raise RuntimeError('Frozen inputs changed')
  return actual
 verify();out.mkdir()
 script=TCL.replace('STRICT',str(root/'build/resource-fit-review/strict-inputs/strict-apf.sdc')).replace('OUTPUT',str(out))
 tcl=out/'audit.tcl';tcl.write_text(script)
 record={'state':'prepared','startedAtUTC':datetime.now(timezone.utc).isoformat(),'inputSHA256':expected,'scriptSHA256':hashlib.sha256(tcl.read_bytes()).hexdigest(),'driverSHA256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'qualification':'Supplemental fitted endpoint reports only; retained exceptions and I/O gaps; no timing acceptance, fit or assembly'}
 def save():
  tmp=out/'status.tmp';tmp.write_text(json.dumps(record,indent=2)+'\n');tmp.replace(out/'status.json')
 save()
 if a.prepare_only:return
 try:
  record['state']='running';save()
  with (out/'audit.log').open('w') as log:subprocess.run([str(a.quartus_bin/'quartus_sta'),'-t',str(tcl)],cwd=root/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
  verify();record.update(state='completed',completedAtUTC=datetime.now(timezone.utc).isoformat(),unchangedInputs=True,reportSHA256={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in out.glob('*/*/*.rpt')});save()
 except Exception as error:
  record.update(state='failed',error=str(error));save();raise
if __name__=='__main__':main()
