# Strict, scoped ordinary payload result capture. No exceptions or fit.
package require ::quartus::project
package require ::quartus::sta
project_open diagnostic
create_timing_netlist -post_map
read_sdc
update_timing_netlist
set targets [get_registers {*payload*|received_bytes* *payload*|result_error*}]
set stream [open ../payload-review/targets.txt w]
set counts [dict create received_bytes 0 result_error 0]
foreach_in_collection reg $targets {
    set name [get_register_info -name $reg]
    if {![regexp {companion_payload_buffer:payload\|(received_bytes|result_error)\[[0-9]+\]$} $name -> kind]} {
        error "Unexpected payload result capture $name"
    }
    dict incr counts $kind
    puts $stream [list TARGET $name]
}
puts $stream [list COUNTS $counts]
close $stream
if {[dict get $counts received_bytes] != 9 || [dict get $counts result_error] != 3} {
    error "Changed payload result capture scope $counts"
}
foreach check {setup hold} {
    report_timing -$check -to $targets -npaths 25 -detail full_path -file ../payload-review/$check.rpt
}
report_clocks -file ../payload-review/clocks.rpt
delete_timing_netlist
project_close -dont_export_assignments
