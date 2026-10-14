# Diagnostic-only proposal. Strict baseline reports remain preserved separately.
# Applies only to the proven length->result capture group, never bitmap/RAM writes.
package require ::quartus::project
package require ::quartus::sta
project_open diagnostic
create_timing_netlist -post_map
read_sdc
update_timing_netlist
set sources [get_registers {*payload*|length*}]
set targets [get_registers {*payload*|received_bytes* *payload*|result_error*}]
set bitmap [get_registers {*payload*|written*}]
set stream [open ../payload-age-review/scopes.txt w]
foreach {kind collection expected pattern} [list \
 length $sources 9 {companion_payload_buffer:payload\|length\[[0-9]+\]$} \
 capture $targets 12 {companion_payload_buffer:payload\|(received_bytes|result_error)\[[0-9]+\]$} \
 bitmap $bitmap 64 {companion_payload_buffer:payload\|written\[[0-9]+\]$}] {
 if {[get_collection_size $collection] != $expected} {error "Changed $kind scope"}
 foreach_in_collection reg $collection {
  set name [get_register_info -name $reg]
  if {![regexp $pattern $name]} {error "Unexpected $kind node $name"}
  puts $stream [list NODE $kind $name]
 }
}
close $stream
set_multicycle_path 2 -setup -from $sources -to $targets
set_multicycle_path 1 -hold -from $sources -to $targets
foreach check {setup hold} {
 report_timing -$check -to $targets -npaths 25 -detail full_path -file ../payload-age-review/capture-$check.rpt
 report_timing -$check -from $bitmap -to $targets -npaths 10 -detail full_path -file ../payload-age-review/bitmap-$check.rpt
 report_timing -$check -from $sources -to $targets -npaths 10 -detail full_path -file ../payload-age-review/length-$check.rpt
}
report_timing -setup -from $sources -to $bitmap -npaths 10 -detail full_path -file ../payload-age-review/length-to-write-setup.rpt
report_sdc -file ../payload-age-review/constraints.rpt
report_clocks -file ../payload-age-review/clocks.rpt
delete_timing_netlist
project_close -dont_export_assignments
