#!/usr/bin/env python3
"""Inventory mapped clock fanout keepers using installed TimeQuest APIs."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from datetime import datetime,timezone

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--candidate-root',type=Path,required=True);p.add_argument('--quartus-bin',type=Path,required=True);p.add_argument('--recovery',action='store_true');a=p.parse_args();root=a.candidate_root.resolve();out=root/('build/supervisor-clock-fanout-review-recovery' if a.recovery else 'build/supervisor-clock-fanout-review')
 if out.exists():raise RuntimeError('Preserve existing inventory')
 expected=json.loads((root/'build/supervisor-map-endpoint-review/status.json').read_text())
 if expected['state']!='completed':raise RuntimeError('Completed endpoint audit required')
 hashes=expected['inputSHA256']
 def verify():
  if {n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in hashes}!=hashes:raise RuntimeError('Mapped inputs changed')
 verify();out.mkdir();record={'state':'running','startedAtUTC':datetime.now(timezone.utc).isoformat(),'qualification':'Mapped clock fanout keeper inventory; review scope/source names before claiming every consumer; no timing changes or fit'}
 def save():(out/'status.json').write_text(json.dumps(record,indent=2)+'\n')
 save()
 tcl=r'''package require ::quartus::project
package require ::quartus::sta
puts [get_fanouts -long_help]
project_open ap_core
create_timing_netlist -post_map
read_sdc
update_timing_netlist
set stream [open "OUTPUT/clock-consumers.txt" w]
foreach_in_collection clock [get_clocks] {
 set name [get_clock_info -name $clock]
 set targets [get_clock_info -targets $clock]
 puts $stream [list CLOCK $name TARGET_COUNT [get_collection_size $targets] POS_REGS [get_clock_info -nreg_pos $clock] NEG_REGS [get_clock_info -nreg_neg $clock]]
 foreach_in_collection target $targets {puts $stream [list CLOCK_TARGET $name [get_node_info -name $target]]}
 set keepers [get_fanouts -no_logic $targets]
 puts $stream [list FANOUT_COUNT $name [get_collection_size $keepers]]
 foreach_in_collection keeper $keepers {puts $stream [list CLOCK_CONSUMER $name [get_node_info -type $keeper] [get_node_info -name $keeper]]}
}
foreach_in_collection reg [all_registers] {puts $stream [list REGISTER [get_register_info -name $reg]]}
close $stream
report_clocks -file "OUTPUT/clocks.rpt"
delete_timing_netlist
project_close
'''.replace('OUTPUT',str(out));script=out/'inventory.tcl';script.write_text(tcl);record['scriptSHA256']=hashlib.sha256(script.read_bytes()).hexdigest();save()
 try:
  with (out/'audit.log').open('w') as log:subprocess.run([str(a.quartus_bin/'quartus_sta'),'-t',str(script)],cwd=root/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
  verify();record.update(state='completed',unchangedInputs=len(hashes),completedAtUTC=datetime.now(timezone.utc).isoformat(),reportSHA256={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in out.iterdir() if f.is_file() and f.name!='status.json'});save()
 except Exception as error:record.update(state='failed',error=str(error));save();raise
if __name__=='__main__':main()
