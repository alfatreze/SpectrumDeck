# Read-only all-corner measurement-image audit. Never imports a new exception.
package require ::quartus::project
package require ::quartus::sta
project_open diagnostic
set failure [catch {
 create_timing_netlist
 read_sdc
 update_timing_netlist
 set cpu_clock {ic|clocks|supervisor|altera_pll_i|general[2].gpll~PLL_OUTPUT_COUNTER|divclk}
 set cpu [get_clocks $cpu_clock]
 if {[get_collection_size $cpu] != 1} {error "Missing fitted supervisor clock"}
 set bridge [get_clocks clk_74a]
 set tap [get_registers {*sld_signaltap* *spi_capture*}]
 if {[get_collection_size $tap] == 0} {error "SignalTap registers absent"}
 file mkdir ../fitted-review
 set stream [open ../fitted-review/scope-counts.txt w]
 puts $stream [list SIGNALTAP_REGISTERS [get_collection_size $tap]]
 close $stream
 foreach model {slow fast} {
  foreach temperature {0 85} {
   set_operating_conditions -model $model -temperature $temperature -voltage 1100
   update_timing_netlist
   set dir "../fitted-review/$model-1100mV-${temperature}C"
   file mkdir $dir
   report_clocks -file "$dir/clocks.rpt"
   report_sdc -file "$dir/constraints.rpt"
   check_timing -file "$dir/coverage.rpt"
   foreach check {setup hold recovery removal} {
    report_timing -$check -npaths 25 -detail full_path -file "$dir/global-$check.rpt"
   }
   foreach check {setup hold} {
    report_timing -$check -from_clock $cpu -to_clock $cpu -npaths 25 -detail full_path -file "$dir/cpu-$check.rpt"
    report_timing -$check -from_clock $bridge -to_clock $bridge -npaths 25 -detail full_path -file "$dir/bridge-$check.rpt"
    report_timing -$check -from $tap -to $tap -npaths 25 -detail full_path -file "$dir/tap-internal-$check.rpt"
    report_timing -$check -from_clock $bridge -to $tap -npaths 25 -detail full_path -file "$dir/bridge-to-tap-$check.rpt"
    report_timing -$check -from $tap -to_clock $bridge -npaths 25 -detail full_path -file "$dir/tap-to-bridge-$check.rpt"
    report_timing -$check -from [get_registers {io_bridge_peripheral:ibs|rx_byte?*?}] -to [get_registers {io_bridge_peripheral:ibs|rx_byte_1?*?}] -npaths 8 -detail full_path -file "$dir/spi-async-$check.rpt"
    report_timing -$check -from [get_registers {io_bridge_peripheral:ibs|rx_byte_1?*?}] -to [get_registers {io_bridge_peripheral:ibs|rx_byte_2?*?}] -npaths 8 -detail full_path -file "$dir/spi-pipeline-$check.rpt"
   }
   report_clock_fmax_summary -file "$dir/fmax.rpt"
   report_min_pulse_width -nworst 25 -file "$dir/min-pulse.rpt"
  }
 }
 delete_timing_netlist
} message]
project_close -dont_export_assignments
if {$failure} {error $message}
