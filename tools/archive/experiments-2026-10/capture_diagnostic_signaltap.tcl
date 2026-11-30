# Run with quartus_stp -t capture.tcl 'hardware name' 'exact device name' NEW_OUTPUT_DIR.
# Acquires only. Never programs the FPGA or chooses a JTAG device automatically.
package require ::quartus::stp
package require ::quartus::jtag
if {[llength $::quartus(args)] != 3} {
 error "Usage: quartus_stp -t capture.tcl HARDWARE EXACT_DEVICE NEW_OUTPUT_DIR"
}
lassign $::quartus(args) hardware device output
set base [file dirname [file normalize [info script]]]
set output [file normalize $output]
if {[file exists $output]} {error "Output exists; preserve previous capture"}
if {[lsearch -exact [get_hardware_names] $hardware] < 0} {error "Requested hardware is not connected"}
if {[lsearch -exact [get_device_names -hardware_name $hardware] $device] < 0} {error "Requested device is not on selected chain"}
if {![regexp -nocase {5CE\(BA4\|FA4\)|5CEBA4|0x02B050DD} $device]} {
 error "Device does not match the diagnostic's Cyclone V target; inspect the chain"
}
foreach file {spi_capture.stp diagnostic.sof} {
 if {![file isfile [file join $base $file]]} {error "Incomplete capture kit: missing $file"}
}
file mkdir $output
foreach file {spi_capture.stp diagnostic.sof} {file copy [file join $base $file] [file join $output $file]}
set info [open [file join $output capture-info.txt] w]
puts $info [list HARDWARE $hardware DEVICE $device]
puts $info {CLOCK clk_74a NOMINAL_PERIOD_NS 13.468 DEPTH 4096}
puts $info {SAMPLED_CAPTURE_ONLY; exported time scale is a display convention, not a measured clock calibration.}
close $info
open_session -name [file join $output spi_capture.stp]
set failed [catch {
 run -hardware_name $hardware -device_name $device -instance spi_capture -signal_set {SPI receive and parser} -trigger {Select asserted} -data_log capture -timeout 60
 foreach format {csv vcd} {
  export_data_log -instance spi_capture -signal_set {SPI receive and parser} -trigger {Select asserted} -data_log capture -filename [file join $output capture.$format] -format $format
 }
} message]
set close_failed [catch {close_session} close_message]
if {$failed} {error $message}
if {$close_failed} {error $close_message}
puts "Capture saved to $output; no FPGA programming performed."
