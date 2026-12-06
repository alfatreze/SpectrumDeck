# Run from <work>/src/fpga via: quartus_sta -t ../../tools/report_fit_timing.tcl
# Capture top failing/worst setup & recovery paths across Slow 85C and Slow 0C.
package require ::quartus::project
package require ::quartus::sta

set rev "ap_core"
if {[llength $quartus(args)] > 0} {
    set rev [lindex $quartus(args) 0]
}
project_open -revision $rev ap_core
create_timing_netlist
read_sdc
update_timing_netlist

file mkdir output_files
report_timing -setup -npaths 25 -detail summary -file output_files/fit_worst_setup_85c.rpt
report_timing -setup -to_clock {ic|mp1|altera_pll_i|general[0].gpll~PLL_OUTPUT_COUNTER|divclk} -npaths 15 -detail summary -file output_files/fit_worst_setup_clksys_85c.rpt
report_timing -recovery -npaths 10 -detail summary -file output_files/fit_worst_recovery.rpt

foreach oc [get_available_operating_conditions] {
    if {[string match "*8_slow_1100mv_0c*" $oc]} {
        set_operating_conditions $oc
        update_timing_netlist
        report_timing -setup -npaths 25 -detail summary -file output_files/fit_worst_setup_0c.rpt
        report_timing -setup -to_clock {ic|mp1|altera_pll_i|general[0].gpll~PLL_OUTPUT_COUNTER|divclk} -npaths 15 -detail summary -file output_files/fit_worst_setup_clksys_0c.rpt
    }
}

delete_timing_netlist
project_close
puts "OK: fit timing report written"
