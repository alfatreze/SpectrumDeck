# Strict diagnostic clock graph trace using previously exercised TimeQuest APIs.
# No constraints added, no fit or physical acceptance.
package require ::quartus::project
package require ::quartus::sta
project_open diagnostic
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

file mkdir ../v9-ram-clocks
set stream [open ../v9-ram-clocks/ram-pins.txt w]
set pins [get_pins -hierarchical {*ram_block*|clk*}]
if {[get_collection_size $pins]==0} {error "No RAM atom clock pins found"}
foreach_in_collection pin $pins {
 set name [get_pin_info -name $pin]
 set found [nearest_clocks $pin {}]
 puts $stream [list RAM_CLOCK_PIN $name $found]
}
puts $stream [list TOTAL [get_collection_size $pins]]
close $stream
report_clocks -file ../v9-ram-clocks/clocks.rpt
delete_timing_netlist
project_close -dont_export_assignments
