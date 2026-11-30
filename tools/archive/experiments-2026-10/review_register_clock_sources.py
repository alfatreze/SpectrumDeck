#!/usr/bin/env python3
"""Trace each mapped register clock pin backward to declared clock targets."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from datetime import datetime,timezone

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--candidate-root',type=Path,required=True);p.add_argument('--quartus-bin',type=Path,required=True);a=p.parse_args();r=a.candidate_root.resolve();out=r/'build/register-clock-source-review'
 if out.exists():raise RuntimeError('Preserve existing trace')
 previous=json.loads((r/'build/supervisor-map-endpoint-review/status.json').read_text());assert previous['state']=='completed';expected=previous['inputSHA256']
 def verify():
  assert {n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in expected}==expected,'Mapped inputs changed'
 verify();out.mkdir();status={'state':'running','startedAtUTC':datetime.now(timezone.utc).isoformat(),'qualification':'Backward clock-pin graph trace to nearest declared clock targets; review unresolved/multiple/collection ownership before acceptance; no constraints or fit'}
 def save():(out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
 save()
 tcl=r'''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
create_timing_netlist -post_map
read_sdc
update_timing_netlist
array set targets {}
array set cache {}
foreach_in_collection clk [get_clocks] {
 set name [get_clock_info -name $clk]
 foreach_in_collection target [get_clock_info -targets $clk] {lappend targets($target) $name}
}
proc nearest_clocks {node trail} {
 global targets cache
 if {[info exists targets($node)]} {return [lsort -unique $targets($node)]}
 if {[info exists cache($node)]} {return $cache($node)}
 if {[lsearch -exact $trail $node]>=0 || [llength $trail]>100} {error "Clock trace cycle/depth at [get_node_info -name $node]"}
 lappend trail $node
 set result {}
 set edges [concat [get_node_info -synch_edges $node] [get_node_info -clock_edges $node] [get_node_info -asynch_edges $node]]
 foreach edge [lsort -unique $edges] {
  if {[get_edge_info -dst $edge] != $node} {error "Unexpected non-incoming clock trace edge"}
  foreach name [nearest_clocks [get_edge_info -src $edge] $trail] {lappend result $name}
 }
 set cache($node) [lsort -unique $result]
 return $cache($node)
}
set stream [open "OUTPUT/register-clock-sources.txt" w]
set total 0
set missing 0
set multiple 0
foreach_in_collection reg [all_registers] {
 incr total
 set name [get_register_info -name $reg]
 set edges [get_register_info -clock_edges $reg]
 set clocks {}
 foreach edge $edges {
  set source [get_edge_info -src $edge]
  set found [nearest_clocks $source {}]
  puts $stream [list PIN_TRACE $name [get_node_info -name $source] $found]
  foreach clock $found {lappend clocks $clock}
 }
 set clocks [lsort -unique $clocks]
 if {[llength $clocks]==0} {incr missing}
 if {[llength $clocks]>1} {incr multiple}
 puts $stream [list REGISTER_CLOCK $name $clocks]
}
puts $stream [list TOTAL $total UNRESOLVED $missing MULTIPLE $multiple]
close $stream
report_clocks -file "OUTPUT/clocks.rpt"
delete_timing_netlist
project_close
'''.replace('OUTPUT',str(out));script=out/'trace.tcl';script.write_text(tcl);status['scriptSHA256']=hashlib.sha256(script.read_bytes()).hexdigest();save()
 try:
  with (out/'audit.log').open('w') as log:subprocess.run([str(a.quartus_bin/'quartus_sta'),'-t',str(script)],cwd=r/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
  verify();status.update(state='completed',unchangedInputs=len(expected),completedAtUTC=datetime.now(timezone.utc).isoformat(),reportSHA256={str(f.relative_to(r)):hashlib.sha256(f.read_bytes()).hexdigest() for f in out.iterdir() if f.is_file() and f.name!='status.json'});save()
 except Exception as error:status.update(state='failed',error=str(error));save();raise
if __name__=='__main__':main()
