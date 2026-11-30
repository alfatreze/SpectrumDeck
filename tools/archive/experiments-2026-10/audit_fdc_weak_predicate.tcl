# Read-only strict post-map audit for the cached weak-sector predicate.
# Adds destination/source scopes; it does not add or alter timing constraints.
package require ::quartus::project
package require ::quartus::sta
project_open ap_core
set failed [catch {
 create_timing_netlist -post_map
 read_sdc
 update_timing_netlist
 set dir ../../fdc-consumer-review
 file mkdir $dir
 set log [open $dir/scopes.txt a]
 foreach {label pattern} {
  count {ic|u765|i_bytes_to_read*}
  sector {ic|u765|i_sector_size*}
  state {ic|u765|state*}
 } {
  set group($label) [get_registers $pattern]
  if {[get_collection_size $group($label)]==0} {error "Missing FDC source scope $label"}
 }
 set weak [get_registers -nowarn {ic|u765|i_weak_multiple*}]
 puts $log [list SCOPE weak_multiple [get_collection_size $weak] {ic|u765|i_weak_multiple*}]
 if {[get_collection_size $weak] != 1} {error "Expected one mapped weak-sector predicate register"}
 foreach_in_collection node $weak {puts $log [list REGISTER weak_multiple [get_register_info -name $node]]}
 close $log
 foreach model {slow fast} {
  foreach temperature {0 85} {
   set_operating_conditions -model $model -temperature $temperature -voltage 1100
   update_timing_netlist
   set corner $dir/$model-${temperature}C
   foreach source {count sector} {
    foreach check {setup hold} {
     report_timing -$check -from $group($source) -to $weak -npaths 10 -detail full_path -file $corner/$source-weak-predicate-$check.rpt
    }
   }
   foreach check {setup hold} {
    report_timing -$check -from $weak -to $group(state) -npaths 10 -detail full_path -file $corner/weak-predicate-state-$check.rpt
   }
  }
 }
 delete_timing_netlist
} message]
project_close -dont_export_assignments
if {$failed} {error $message}
