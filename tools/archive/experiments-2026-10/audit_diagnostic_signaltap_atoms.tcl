package require ::quartus::project
package require ::quartus::atoms
project_open diagnostic
set failed [catch {
 read_atom_netlist -type cmp
 file mkdir ../fitted-atoms
 set stream [open ../fitted-atoms/parameters.txt w]
 foreach_in_collection atom [get_atom_nodes] {
  set name [get_atom_node_info -key NAME -node $atom]
  set type [get_atom_node_info -key TYPE -node $atom]
  if {![regexp -nocase {ram|pll|io_pad|io_ibuf|io_obuf|ddio} $type] && ![regexp {^io_pad_controller:ipm\|(rx_timeout|auto_poll_cnt|heartbeat_cnt|cont1_key)\[} $name]} {continue}
  puts $stream [list ATOM $atom NAME $name TYPE $type]
  foreach key [get_legal_info_keys -node $atom -type ALL] {
   if {[regexp -nocase {^object} $key]} {continue}
   if {[regexp -nocase {power|initial|register|mode|clock|clk|freq|divide|multiply|phase|width|depth|oe|enable|location|constant|termination} $key]} {
    if {![catch {get_atom_node_info -key $key -node $atom} value]} {puts $stream [list PARAM $key $value]}
   }
  }
 }
 close $stream
 unload_atom_netlist
} message]
project_close -dont_export_assignments
if {$failed} {error $message}
