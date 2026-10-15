# Strict mapped endpoint audit only: no timing exceptions or guessed delays.
package require ::quartus::project
package require ::quartus::sta
project_open diagnostic
create_timing_netlist -post_map
read_sdc
update_timing_netlist
set inventory [open ../spi-capture-review/endpoints.txt w]
proc exact_register {pattern name} {
 set collection [get_registers $pattern]
 if {[get_collection_size $collection] != 1} {error "SPI scope changed: $pattern"}
 foreach_in_collection node $collection {
  if {[get_register_info -name $node] ne $name} {error "Unexpected SPI node"}
 }
 return $collection
}
for {set bit 0} {$bit < 8} {incr bit} {
 foreach stem {rx_byte rx_byte_1 rx_byte_2} {
  set name [format {io_bridge_peripheral:ibs|%s[%d]} $stem $bit]
  set pattern "io_bridge_peripheral:ibs|${stem}?${bit}?"
  set node($stem) [exact_register $pattern $name]
  puts $inventory [list REGISTER $stem $bit $name]
 }
 foreach check {setup hold} {
  report_timing -$check -from $node(rx_byte) -to $node(rx_byte_1) -npaths 1 -detail full_path -file ../spi-capture-review/bit-$bit-async-$check.rpt
  report_timing -$check -from $node(rx_byte_1) -to $node(rx_byte_2) -npaths 1 -detail full_path -file ../spi-capture-review/bit-$bit-pipeline-$check.rpt
 }
}
foreach {key pattern name} {
 done {io_bridge_peripheral:ibs|rx_byte_done} {io_bridge_peripheral:ibs|rx_byte_done}
 first {io_bridge_peripheral:ibs|synch_3:s03|stage_1?0?} {io_bridge_peripheral:ibs|synch_3:s03|stage_1[0]}
 second {io_bridge_peripheral:ibs|synch_3:s03|stage_2?0?} {io_bridge_peripheral:ibs|synch_3:s03|stage_2[0]}
 output {io_bridge_peripheral:ibs|synch_3:s03|o?0?} {io_bridge_peripheral:ibs|synch_3:s03|o[0]}
 history {io_bridge_peripheral:ibs|synch_3:s03|stage_3?0?} {io_bridge_peripheral:ibs|synch_3:s03|stage_3[0]}
 pulse1 {io_bridge_peripheral:ibs|rx_byte_done_r_1} {io_bridge_peripheral:ibs|rx_byte_done_r_1}
 pulse2 {io_bridge_peripheral:ibs|rx_byte_done_r_2} {io_bridge_peripheral:ibs|rx_byte_done_r_2}
} {
 set control($key) [exact_register $pattern $name]
 puts $inventory [list CONTROL $key $name]
}
close $inventory
foreach {source target} {done first first second second output output history output pulse1 history pulse1 pulse1 pulse2} {
 foreach check {setup hold} {
  report_timing -$check -from $control($source) -to $control($target) -npaths 1 -detail full_path -file ../spi-capture-review/control-$source-$target-$check.rpt
 }
}
set data2 [get_registers {io_bridge_peripheral:ibs|rx_byte_2?*?}]
if {[get_collection_size $data2] != 8} {error "Changed SPI parser data scope"}
foreach check {setup hold} {
 report_timing -$check -from $data2 -npaths 200 -detail full_path -file ../spi-capture-review/parser-$check.rpt
 report_timing -$check -from $control(pulse2) -npaths 200 -detail full_path -file ../spi-capture-review/consumer-enable-$check.rpt
}
report_sdc -file ../spi-capture-review/constraints.rpt
check_timing -file ../spi-capture-review/coverage.rpt
delete_timing_netlist
project_close -dont_export_assignments
