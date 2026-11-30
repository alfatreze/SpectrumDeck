# Strict diagnostic clock graph trace using previously exercised TimeQuest APIs.
# No constraints added, no fit or physical acceptance.
package require ::quartus::project
package require ::quartus::sta
project_open ap_core
create_timing_netlist -post_map
read_sdc
update_timing_netlist
file mkdir ../../map-clock-review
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
set stream [open "../../map-clock-review/register-clock-sources.txt" w]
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
set stream [open "../../map-clock-review/clock-consumers.txt" w]
foreach_in_collection clock [get_clocks] {
 set name [get_clock_info -name $clock]
 set nodes [get_clock_info -targets $clock]
 puts $stream [list CLOCK $name POS_REGS [get_clock_info -nreg_pos $clock] NEG_REGS [get_clock_info -nreg_neg $clock]]
 foreach_in_collection node $nodes {puts $stream [list TARGET $name [get_node_info -name $node]]}
 foreach_in_collection node [get_fanouts -no_logic $nodes] {puts $stream [list CONSUMER $name [get_node_info -type $node] [get_node_info -name $node]]}
}
close $stream
check_timing -file ../../map-clock-review/coverage.rpt
report_clocks -file "../../map-clock-review/clocks.rpt"
set stream [open ../../map-clock-review/ram-pins.txt w]
set pins [get_pins -hierarchical {*ram_block*|clk*}]
if {[get_collection_size $pins]==0} {error "No RAM atom clock pins"}
foreach_in_collection pin $pins {
 puts $stream [list RAM_CLOCK_PIN [get_pin_info -name $pin] [nearest_clocks $pin {}]]
}
puts $stream [list TOTAL [get_collection_size $pins]]
close $stream
delete_timing_netlist
project_close -dont_export_assignments
