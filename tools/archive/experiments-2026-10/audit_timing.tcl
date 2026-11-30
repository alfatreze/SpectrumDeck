# Run from a compiled src/fpga folder with quartus_sta -t ../../tools/audit_timing.tcl.
# Report real node matches and newly exposed paths; never relax constraints here.
package require ::quartus::project
package require ::quartus::sta
# Pass --post-map for clock/constraint validation before placement.
# Post-map delays are estimates and cannot establish physical timing closure.
set post_map [expr {[lsearch -exact $quartus(args) {--post-map}] >= 0}]
project_open ap_core
if {$post_map} { create_timing_netlist -post_map } else { create_timing_netlist }
foreach pin {ic|ce_7mp|clk ic|ce_7mp|q ic|pix_clk|clk ic|pix_clk|q ic|pix_clk_90|clk ic|pix_clk_90|q} {
    set count [get_collection_size [get_pins $pin]]
    puts "SPECTRUMDECK_NODE $pin $count"
    if {$count != 1} { error "Expected one clock pin for $pin, got $count" }
}
read_sdc
update_timing_netlist
set report_dir ../../build/timing-audit
if {$post_map} { append report_dir {-post-map} }
file mkdir $report_dir
report_clocks -file $report_dir/clocks.rpt
report_clock_transfers -file $report_dir/clock-transfers.rpt
report_sdc -file $report_dir/constraints.rpt
report_timing -setup -npaths 20 -detail full_path -file $report_dir/setup-paths.rpt
report_timing -hold -npaths 20 -detail full_path -file $report_dir/hold-paths.rpt
report_timing -recovery -npaths 20 -detail full_path -file $report_dir/recovery-paths.rpt
report_timing -removal -npaths 20 -detail full_path -file $report_dir/removal-paths.rpt
foreach {box prefix} {command_box ic|icb|transfer|command_box status_box ic|icb|transfer|status_box controller ic|controller_input|transfer} {
    set source [get_registers "$prefix|held_data*"]
    set target [get_registers "$prefix|dst_data*"]
    if {[get_collection_size $source] == 0 || [get_collection_size $target] == 0} {
        error "Mailbox coverage absent: $box"
    }
    report_timing -setup -from $source -to $target -npaths 10 -detail full_path -file $report_dir/$box-setup.rpt
    report_timing -hold -from $source -to $target -npaths 10 -detail full_path -file $report_dir/$box-hold.rpt
}
set download_port [get_registers {ic|guest_download_port|guest_*}]
if {[get_collection_size $download_port] == 0} { error "Missing registered guest download port" }
foreach check {setup hold} {
    report_timing -$check -to $download_port -npaths 20 -detail full_path -file $report_dir/download-capture-$check.rpt
    report_timing -$check -from $download_port -npaths 20 -detail full_path -file $report_dir/download-consumers-$check.rpt
}
set video_stage [get_registers {ic|video_output_stage|staged*}]
if {[get_collection_size $video_stage] != 27} { error "Expected 27 preserved RGB/sync handoff registers" }
set supervisor [get_registers {ic|u_cpu|*}]
if {[get_collection_size $supervisor] == 0} { error "Missing supervisor timing registers" }
foreach check {setup hold} {
    report_timing -$check -to $video_stage -npaths 10 -detail full_path -file $report_dir/video-capture-$check.rpt
    report_timing -$check -from $video_stage -npaths 10 -detail full_path -file $report_dir/video-output-$check.rpt
    report_timing -$check -to $supervisor -npaths 20 -detail full_path -file $report_dir/supervisor-input-$check.rpt
}
set saa_bus [get_registers {ic|saa_write_port|local_*}]
set saa_receiver [get_registers {ic|saa1099|*}]
if {[get_collection_size $saa_bus] == 0 || [get_collection_size $saa_receiver] == 0} {
    error "Missing SAA bus/receiver timing endpoints"
}
foreach check {setup hold} {
    report_timing -$check -to $saa_bus -npaths 10 -detail full_path -file $report_dir/saa-capture-$check.rpt
    report_timing -$check -to $saa_receiver -npaths 20 -detail full_path -file $report_dir/saa-receiver-$check.rpt
}
set rom_route [get_registers {ic|guest_download_port|guest_rom_load*}]
if {[get_collection_size $rom_route] == 0} { error "Missing registered ROM route predicate" }
foreach check {setup hold} {
    report_timing -$check -to $rom_route -npaths 10 -detail full_path -file $report_dir/rom-route-capture-$check.rpt
    report_timing -$check -from $rom_route -npaths 20 -detail full_path -file $report_dir/rom-route-consumers-$check.rpt
}
set snapshot_header [get_registers {ic|snap_loader|snap_hdrlen*}]
if {[get_collection_size $snapshot_header] == 0} { error "Missing snapshot header-length registers" }
foreach check {setup hold} {
    report_timing -$check -to $snapshot_header -npaths 20 -detail full_path -file $report_dir/snapshot-header-$check.rpt
}
# Related-clock MMIO bank/selection/response pipeline: each stage is timed.
set mmio_bank [get_registers {ic|mmio_response|bank_words*}]
set mmio_response [get_registers {ic|mmio_response|response_data*}]
set mmio_fast_data [get_registers {ic|mmio_response|fast_data*}]
set mmio_captured [get_registers {ic|mmio_response|captured}]
if {[get_collection_size $mmio_response] != 32 || [get_collection_size $mmio_fast_data] != 32 || [get_collection_size $mmio_captured] != 1} {
    error "Expected 32 fast data, 32 CPU response and one capture permission registers"
}
set mmio_request [get_registers {ic|mmio_response|request_address* ic|mmio_response|request_tag}]
set mmio_select [get_registers {ic|mmio_response|selected_address* ic|mmio_response|active_tag ic|mmio_response|selecting}]
set mmio_response_tag [get_registers {ic|mmio_response|response_tag}]
set mmio_pending [get_registers {ic|mmio_response|pending ic|mmio_response|cancelled}]
set mmio_ready [get_registers {ic|pico_mem_ready}]
foreach nodes [list $mmio_bank $mmio_response $mmio_request $mmio_select $mmio_response_tag $mmio_pending $mmio_ready] {
    if {[get_collection_size $nodes] == 0} { error "Missing MMIO response pipeline stage" }
}
foreach check {setup hold} {
    report_timing -$check -to $mmio_bank -npaths 20 -detail full_path -file $report_dir/mmio-bank-$check.rpt
    report_timing -$check -from $mmio_bank -to $mmio_fast_data -npaths 20 -detail full_path -file $report_dir/mmio-select-$check.rpt
    report_timing -$check -from $mmio_fast_data -to $mmio_response -npaths 32 -detail full_path -file $report_dir/mmio-cpu-capture-$check.rpt
    report_timing -$check -to $mmio_captured -npaths 20 -detail full_path -file $report_dir/mmio-capture-permission-$check.rpt
    report_timing -$check -from $mmio_response -to $supervisor -npaths 20 -detail full_path -file $report_dir/mmio-response-$check.rpt
    report_timing -$check -from $mmio_request -to $mmio_select -npaths 20 -detail full_path -file $report_dir/mmio-request-$check.rpt
    report_timing -$check -from $mmio_response_tag -to $mmio_pending -npaths 20 -detail full_path -file $report_dir/mmio-completion-$check.rpt
    report_timing -$check -to $mmio_ready -npaths 20 -detail full_path -file $report_dir/mmio-ready-$check.rpt
}
# Keep MMIO/status crossings visible separately from supervisor RAM paths.
set sector_service [get_registers {ic|sector_requests|*}]
if {[get_collection_size $sector_service] == 0} { error "Missing sector service ownership registers" }
foreach check {setup hold} {
    report_timing -$check -to $sector_service -npaths 20 -detail full_path -file $report_dir/sector-service-capture-$check.rpt
    report_timing -$check -from $sector_service -npaths 20 -detail full_path -file $report_dir/sector-service-consumers-$check.rpt
}
foreach {label pattern} {disk765 {ic|u765|sd_lba*} disk1793 {ic|wd1793|scan_addr* ic|wd1793|buff_a* ic|wd1793|sd_block* ic|wd1793|scan_active*} virtual_sd {ic|sd_card|sd_lba*} speed {ic|speed_req*}} {
    set source [get_registers $pattern]
    if {[get_collection_size $source] == 0} { error "Missing MMIO source: $label" }
    foreach check {setup hold} {
        report_timing -$check -from $source -to $supervisor -npaths 10 -detail full_path -file $report_dir/mmio-$label-$check.rpt
        report_timing -$check -from $source -to $mmio_bank -npaths 10 -detail full_path -file $report_dir/mmio-$label-bank-$check.rpt
    }
}
# TAP navigation now stages the block-list lookup before seek arithmetic.
set tape_index [get_registers {ic|tape|tape|seek_index*}]
if {[get_collection_size $tape_index] != 5} { error "Expected five staged TAP index registers" }
set tape_seek [get_registers {ic|tape|tape|seek_remaining*}]
set tape_address [get_registers {ic|tape|tape|addr*}]
if {[get_collection_size $tape_seek] == 0 || [get_collection_size $tape_address] == 0} { error "Missing staged TAP seek endpoints" }
puts "SPECTRUMDECK_TAPE_SEEK [get_collection_size $tape_seek] [get_collection_size $tape_address]"
foreach check {setup hold} {
    report_timing -$check -to $tape_index -npaths 20 -detail full_path -file $report_dir/tape-seek-index-$check.rpt
    report_timing -$check -to $tape_seek -npaths 20 -detail full_path -file $report_dir/tape-seek-lookup-$check.rpt
    report_timing -$check -from $tape_seek -to $tape_address -npaths 20 -detail full_path -file $report_dir/tape-seek-arithmetic-$check.rpt
}

# SDRAM input capture and relay share the falling edge (full-cycle route),
# then transfer into the rising-edge data bank (half-cycle route). Time both.
set sdram_capture [get_registers {ic|ram|read_data*}]
set sdram_relay [get_registers {ic|ram|read_transfer[*]}]
set sdram_data [get_registers {ic|ram|data[*]}]
if {[get_collection_size $sdram_capture] != 16 || [get_collection_size $sdram_relay] != 16 || [get_collection_size $sdram_data] != 16} {
    error "Expected three sixteen-bit SDRAM capture/relay/data banks"
}
set sdram_capture_clocks [get_pins {ic|ram|read_data[*]|clk}]
if {[get_collection_size $sdram_capture_clocks] != 16} { error "Expected sixteen SDRAM capture clock pins" }
foreach_in_collection pin $sdram_capture_clocks {
    puts "SPECTRUMDECK_SDRAM_CAPTURE_CLOCK_PIN [get_pin_info -name $pin]"
}
foreach check {setup hold} {
    report_timing -$check -from $sdram_capture -to $sdram_relay -npaths 20 -detail full_path -file $report_dir/sdram-capture-relay-$check.rpt
    report_timing -$check -from $sdram_relay -to $sdram_data -npaths 20 -detail full_path -file $report_dir/sdram-capture-transfer-$check.rpt
}

# Functional CPU reset is separate from the APF-only guest release. Audit
# both its asynchronous inputs and its normally timed final-stage consumers.
set cpu_release_nodes [get_registers {ic|cpu_functional_release|release_pipe*}]
set cpu_release_final [get_registers "ic|cpu_functional_release|release_pipe\[2\]"]
set guest_cpu_nodes [get_registers {ic|cpu|*}]
if {[get_collection_size $cpu_release_nodes] != 3 || [get_collection_size $cpu_release_final] != 1 || [get_collection_size $guest_cpu_nodes] == 0} {
    error "Missing preserved functional CPU reset chain/consumers"
}
foreach_in_collection pin [get_pins {ic|cpu_functional_release|release_pipe*|*}] {
    puts "SPECTRUMDECK_CPU_RESET_PIN [get_pin_info -name $pin]"
}
foreach check {setup hold recovery removal} {
    report_timing -$check -to $cpu_release_nodes -npaths 20 -detail full_path -file $report_dir/cpu-reset-input-$check.rpt
    report_timing -$check -from $cpu_release_final -to $guest_cpu_nodes -npaths 20 -detail full_path -file $report_dir/cpu-reset-consumers-$check.rpt
}

check_timing -file $report_dir/coverage.rpt
delete_timing_netlist
project_close
