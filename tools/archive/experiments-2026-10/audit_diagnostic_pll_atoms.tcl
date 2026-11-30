# Read mapped PLL parameters only. Never write/export an atom netlist.
package require ::quartus::project
package require ::quartus::atoms
project_open diagnostic
set code [catch {
 read_atom_netlist -type map
 file mkdir ../pll-atom-review
 set stream [open ../pll-atom-review/parameters.txt w]
 set count 0
 foreach_in_collection atom [get_atom_nodes] {
  set name [get_atom_node_info -key NAME -node $atom]
  if {![regexp -nocase {pll} [get_atom_node_info -key TYPE -node $atom]]} {continue}
  incr count
  puts $stream [list ATOM $atom NAME $name TYPE [get_atom_node_info -key TYPE -node $atom]]
  foreach key [get_legal_info_keys -node $atom -type ALL] {
   if {[regexp -nocase {^object} $key]} {continue}
   if {[catch {get_atom_node_info -key $key -node $atom} value]} {
    puts $stream [list UNAVAILABLE $key $value]
   } else {
    puts $stream [list PARAM $key $value]
   }
  }
 }
 puts $stream [list TOTAL $count]
 close $stream
 if {$count == 0} {error "No mapped PLL atoms found"}
 unload_atom_netlist
} message]
project_close -dont_export_assignments
if {$code} {error $message}
