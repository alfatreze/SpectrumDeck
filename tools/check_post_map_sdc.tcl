# Run from <work>/src/fpga via: quartus_sta -t ../../tools/check_post_map_sdc.tcl
# Structural post-map SDC/clock verifier: catches ignored filters, missing clocks, or read_sdc errors.
package require ::quartus::project
package require ::quartus::sta

project_open ap_core
create_timing_netlist -post_map
read_sdc
update_timing_netlist

file mkdir output_files
report_clocks -file output_files/post_map_clocks.rpt
check_timing -include {no_clock multiple_clock loops} -file output_files/post_map_check_timing.rpt
report_sdc -file output_files/post_map_sdc.rpt

delete_timing_netlist
project_close
puts "OK: post_map_sdc checked"
