# Strict ordinary constraints, read-only mapped physical-measurement review.
package require ::quartus::project
package require ::quartus::sta
project_open ap_core
set failed [catch {
 create_timing_netlist -post_map
 read_sdc
 update_timing_netlist
 set dir ../../map-audit
 file mkdir $dir
 report_clocks -file $dir/clocks.rpt
 report_sdc -file $dir/constraints.rpt
 report_clock_transfers -file $dir/transfers.rpt
 check_timing -file $dir/coverage.rpt
 set stream [open $dir/scopes.txt w]
 foreach {label pattern} {
  pico {ic|u_cpu|*}
  spectrum {ic|cpu|*}
  gs {ic|gs|cpu|*}
  fdc {ic|u765|*}
  native_bus {ic|integration|native_bus|*}
  guest_control {ic|integration|guest|control|*}
  frontend {ic|integration|frontend|*}
  broker {ic|integration|transport|*}
  update_channel {ic|integration_updates|*}
  pad {ipm|*}
 } {
  set nodes [get_registers $pattern]
  puts $stream [list SCOPE $label [get_collection_size $nodes] $pattern]
  if {[get_collection_size $nodes]==0} {error "Missing retained scope $label"}
 }
 close $stream
 foreach model {slow fast} {
  foreach temperature {0 85} {
   set_operating_conditions -model $model -temperature $temperature -voltage 1100
   update_timing_netlist
   set corner $dir/$model-${temperature}C
   file mkdir $corner
   foreach check {setup hold recovery removal} {
    report_timing -$check -npaths 20 -detail full_path -file $corner/global-$check.rpt
   }
   foreach {label pattern} {pico {ic|u_cpu|*} spectrum {ic|cpu|*} fdc {ic|u765|*} integration {ic|integration|*}} {
    set nodes [get_registers $pattern]
    foreach check {setup hold} {
     report_timing -$check -to $nodes -npaths 10 -detail full_path -file $corner/$label-$check.rpt
    }
   }
   report_min_pulse_width -nworst 10 -file $corner/min-pulse.rpt
  }
 }
 delete_timing_netlist
} message]
project_close -dont_export_assignments
if {$failed} {error $message}
