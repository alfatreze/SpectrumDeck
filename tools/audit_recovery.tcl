# Run against the completed candidate database; does not modify its constraints.
package require ::quartus::project
package require ::quartus::sta
project_open ap_core
create_timing_netlist
read_sdc
update_timing_netlist
set out ../../build/recovery-audit
file mkdir $out
report_timing -recovery -npaths 30 -detail full_path -file $out/recovery.rpt
report_timing -removal -npaths 30 -detail full_path -file $out/removal.rpt
report_timing -setup -from_clock {core_top:ic|ce_7mp} -to_clock {clk_74a} -npaths 30 -detail full_path -file $out/supervisor-to-bridge-setup.rpt
report_timing -hold -from_clock {core_top:ic|ce_7mp} -to_clock {clk_74a} -npaths 30 -detail full_path -file $out/supervisor-to-bridge-hold.rpt
report_timing -setup -from_clock {clk_74a} -to_clock {core_top:ic|ce_7mp} -npaths 30 -detail full_path -file $out/bridge-to-supervisor-setup.rpt
report_timing -hold -from_clock {clk_74a} -to_clock {core_top:ic|ce_7mp} -npaths 30 -detail full_path -file $out/bridge-to-supervisor-hold.rpt
delete_timing_netlist
project_close
