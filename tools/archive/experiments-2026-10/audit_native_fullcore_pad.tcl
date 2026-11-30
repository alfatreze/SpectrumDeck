# Read-only PAD startup fields, including fitter duplicates when used post-fit.
# No netlist write or reset edit.
package require ::quartus::project
package require ::quartus::atoms
project_open ap_core
set code [catch {
 read_atom_netlist -type map
 file mkdir ../../map-pad-powerup-review
 set stream [open ../../map-pad-powerup-review/parameters.txt w]
 set count 0
 foreach_in_collection atom [get_atom_nodes] {
  set name [get_atom_node_info -key NAME -node $atom]
  if {![regexp {^io_pad_controller:ipm\|(rx_timeout|auto_poll_cnt|heartbeat_cnt|cont1_key)\[[0-9]+\](~DUPLICATE[0-9]*)?$} $name]} {continue}
  incr count
  puts $stream [list ATOM $atom NAME $name TYPE [get_atom_node_info -key TYPE -node $atom]]
  foreach key [get_legal_info_keys -node $atom -type ALL] {
   if {[regexp -nocase {power|initial|register|atom_type} $key]} {
    if {[regexp -nocase {^object} $key]} {continue}
    puts $stream [list PARAM $key [get_atom_node_info -key $key -node $atom]]
   }
  }
 }
 puts $stream [list TOTAL $count]
 close $stream
 if {$count == 0} {error "No mapped PAD counter/key atoms found"}
 unload_atom_netlist
} message]
project_close -dont_export_assignments
if {$code} {error $message}
