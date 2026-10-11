# Run from a compiled src/fpga folder with quartus_sta -t ../../tools/audit_timing.tcl.
# Report real node matches and newly exposed paths; never relax constraints here.
package require ::quartus::project
package require ::quartus::sta
# Pass --post-map for clock/constraint validation before placement.
# Post-map delays are estimates and cannot establish physical timing closure.
set post_map [expr {[lsearch -exact $quartus(args) {--post-map}] >= 0}]
project_open ap_core
if {$post_map} { create_timing_netlist -post_map } else { create_timing_netlist }
foreach pin {ic|ce_7mp|clk ic|ce_7mp|q ic|pix_clk|clk ic|pix_clk|q ic|pix_clk_90|clk ic|pix_clk_90|q} {
    set count [get_collection_size [get_pins $pin]]
    puts "SPECTRUMDECK_NODE $pin $count"
    if {$count != 1} { error "Expected one clock pin for $pin, got $count" }
}
read_sdc
update_timing_netlist
set report_dir ../../build/timing-audit
if {$post_map} { append report_dir {-post-map} }
file mkdir $report_dir
report_clocks -file $report_dir/clocks.rpt
report_clock_transfers -file $report_dir/clock-transfers.rpt
report_sdc -file $report_dir/constraints.rpt
report_timing -setup -npaths 20 -detail full_path -file $report_dir/setup-paths.rpt
report_timing -hold -npaths 20 -detail full_path -file $report_dir/hold-paths.rpt
check_timing -file $report_dir/coverage.rpt
delete_timing_netlist
project_close
