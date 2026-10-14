# Strict standalone diagnostic audit. No constraint relaxation or guest endpoints.
package require ::quartus::project
package require ::quartus::sta
project_open diagnostic
create_timing_netlist -post_map
read_sdc
update_timing_netlist
set out ../analysis
report_clocks -file $out/clocks.rpt
report_clock_transfers -file $out/clock-transfers.rpt
report_sdc -file $out/constraints.rpt
check_timing -file $out/coverage.rpt
foreach check {setup hold recovery removal} {
    report_timing -$check -npaths 50 -detail full_path -file $out/$check.rpt
}
set stream [open $out/register-clocks.rpt w]
foreach_in_collection reg [all_registers] {
    puts $stream [list REGISTER [get_register_info -name $reg] EDGES [get_register_info -clock_edges $reg]]
}
close $stream
delete_timing_netlist
project_close -dont_export_assignments
