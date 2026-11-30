#
# user core constraints
#
# put your clock groups in here as well as any net assignments
# APF derives the PLL clocks before reading this file.
# Divider register pins were matched in the candidate post-map TimeQuest netlist.
create_generated_clock -name {core_top:ic|ce_7mp} \
 -source [get_pins {ic|ce_7mp|clk}] -edges {1 3 33} \
 [get_pins {ic|ce_7mp|q}]
create_generated_clock -name {core_top:ic|pix_clk} \
 -source [get_pins {ic|pix_clk|clk}] -edges {1 17 33} \
 [get_pins {ic|pix_clk|q}]
create_generated_clock -name {core_top:ic|pix_clk_90} \
 -source [get_pins {ic|pix_clk_90|clk}] -edges {9 25 41} \
 [get_pins {ic|pix_clk_90|q}]

# The fixed SDRAM DDIO launches high=0/low=1 from this same system clock.
# Exact source/output identities verified in the immutable SDRAM map probe.
set sdram_clock_source [get_pins {ic|ram|read_data[0]|clk}]
set sdram_clock_output [get_ports {dram_clk}]
if {[get_collection_size $sdram_clock_source] != 1 || [get_collection_size $sdram_clock_output] != 1} { error "Missing SDRAM forwarded clock endpoints" }
create_generated_clock -name spectrumdeck_sdram -source $sdram_clock_source -invert $sdram_clock_output

# Keep all outputs derived from clk_74a related, including 112/56 MHz.
# Independent board/bridge clock families remain asynchronous.
# Quartus Lite SDC 1.5 requires explicit generated-clock family patterns.
set_clock_groups -asynchronous \
 -group {bridge_spiclk} \
 -group {clk_74a ic|mp1|* core_top:ic|ce_7mp core_top:ic|pix_clk core_top:ic|pix_clk_90 spectrumdeck_sdram} \
 -group {clk_74b ic|audio_mixer|audio_pll|*}
derive_clock_uncertainty

# ULA.CPUClk is contention state used for clock enables, not a register clock.
# No fabricated 3.5 MHz base clock or blanket 56->112 MHz multicycle allowance.

# Effective clock is only half of the system clock, so allow 2 clock cycles for the paths in the T80 cpu
set_multicycle_path -from {ic|cpu|*} -setup 2
set_multicycle_path -from {ic|cpu|*} -hold 1

set_multicycle_path -to   {ic|cpu|*} -setup 2
set_multicycle_path -to   {ic|cpu|*} -hold 1

# PicoRV32 advances on every ce_7mp edge: use ordinary single-cycle timing.

# The CE is only active in every 2 clocks, so allow 2 clock cycles
set_multicycle_path -from {ic|tape|*} -setup 2
set_multicycle_path -from {ic|tape|*} -hold 1

set_multicycle_path -from {ic|wd1793|sbuf|*} -setup 2
set_multicycle_path -from {ic|wd1793|sbuf|*} -hold 1
set_multicycle_path -from {ic|wd1793|edsk_rtl_0|*} -setup 2
set_multicycle_path -from {ic|wd1793|edsk_rtl_0|*} -hold 1
set_multicycle_path -from {ic|wd1793|layout_r*} -setup 2
set_multicycle_path -from {ic|wd1793|layout_r*} -hold 1
set_multicycle_path -from {ic|wd1793|disk_track*} -setup 2
set_multicycle_path -from {ic|wd1793|disk_track*} -hold 1
set_multicycle_path -from {ic|wd1793|edsk_addr*} -setup 2
set_multicycle_path -from {ic|wd1793|edsk_addr*} -hold 1
set_multicycle_path -to   {ic|wd1793|state[*]} -setup 2
set_multicycle_path -to   {ic|wd1793|state[*]} -hold 1
set_multicycle_path -to   {ic|wd1793|wait_time[*]} -setup 2
set_multicycle_path -to   {ic|wd1793|wait_time[*]} -hold 1

set_false_path -to {ic|wd1793|s_seekerr}

set_multicycle_path -from {ic|u765|sbuf|*} -setup 2
set_multicycle_path -from {ic|u765|sbuf|*} -hold 1
set_multicycle_path -from {ic|u765|image_track_offsets_rtl_0|*} -setup 2
set_multicycle_path -from {ic|u765|image_track_offsets_rtl_0|*} -hold 1
set_multicycle_path -to   {ic|u765|pcn[*]} -setup 2
set_multicycle_path -to   {ic|u765|pcn[*]} -hold 1
set_multicycle_path -to   {ic|u765|ncn[*]} -setup 2
set_multicycle_path -to   {ic|u765|ncn[*]} -hold 1
set_multicycle_path -to   {ic|u765|state[*]} -setup 2
set_multicycle_path -to   {ic|u765|state[*]} -hold 1
set_multicycle_path -to   {ic|u765|status[*]} -setup 2
set_multicycle_path -to   {ic|u765|status[*]} -hold 1

set_multicycle_path -from {ic|load} -setup 2
set_multicycle_path -from {ic|load} -hold 1

set_multicycle_path -to   {ic|turbosound|*} -setup 2
set_multicycle_path -to   {ic|turbosound|*} -hold 1

set_false_path -from {ic|init_reset}
set_false_path -from {core_top:ic|pause_z80}
#set_false_path -from {ic|hps_io|cfg*}
#set_false_path -from {ic|hps_io|status*}
set_false_path -from {ic|arch_reset}
set_false_path -from {ic|snap_loader|snap_reset}
#set_false_path -from {ic|kbd|Fn*}
#set_false_path -from {ic|kbd|mod*}
set_false_path -from {ic|plus3}
set_false_path -from {ic|zx48}
set_false_path -from {ic|p1024}
set_false_path -from {ic|pf1024}
#set_false_path -from {ic|hps_io|status[*]}

set_false_path -from {core_top:ic|ULA:ULA|*} -to {core_top:ic|osdram:osdram|*}
#set_false_path -from {ic|page_reg_plus3*}
#set_false_path -from {ic|page_reg_plus3[*]}
#set_false_path -from {ic|page_reg_plus3*}
#set_false_path -from {core_top:ic|u765:u765|*}
#set_false_path -from {core_top:ic|u765:u765|i_bytes_to_read*}
#set_false_path -from {core_top:ic|u765:u765|i_bytes_to_read[*]}
#set_false_path -to {core_top:ic|u765:u765|next_weak_sector*}
#set_false_path -to {core_top:ic|u765:u765|next_weak_sector[*]}
#set_false_path -to {core_top:ic|u765:u765|next_weak_sector[*][*]}
##set_false_path -to {core_top:ic|ULA:ULA|INT}
#set_false_path -from {core_top:ic|m128} -to {core_top:ic|ULA:ULA|AttrOut[*]}




# PROVED-BY: tests/formal/cdc_mailbox/cdc_mailbox.sby (held_data immutability + 5-edge settle window)
# Acknowledged, stable bundled-data mailboxes. These exceptions apply only to
# preserved holding/capture registers; local logic remains normally timed.
# Capture waits three synchronizer stages plus two settling edges; source data
# is immutable until acknowledgement returns through three source-clock edges.
# 20 ns max delay (including TimeQuest clock latency terms) is conservative
# against the >=5 receiving-edge window. Review actual skew at fitted sign-off.
foreach prefix {ic|icb|transfer|command_box ic|icb|transfer|status_box ic|controller_input|transfer} {
    set held [get_registers "$prefix|held_data*" ]
    set captured [get_registers "$prefix|dst_data*" ]
    set req [get_registers "$prefix|request_toggle" ]
    set req_first [get_registers "$prefix|request_sync\[0\]" ]
    set ack [get_registers "$prefix|acknowledge_toggle" ]
    set ack_first [get_registers "$prefix|acknowledge_sync\[0\]" ]
    foreach nodes [list $held $captured $req $req_first $ack $ack_first] {
        if {[get_collection_size $nodes] == 0} { error "Missing mailbox timing nodes: $prefix" }
    }
    set_max_delay -from $held -to $captured 20.000
    set_min_delay -from $held -to $captured 0.000
    # Only the first control synchronizer flop samples across domains.
    set_false_path -from $req -to $req_first
    set_false_path -from $ack -to $ack_first
}
# PROVED-BY: tests/formal/reset_release/reset_release.sby (asynchronous assert + 3-edge release)
# Raw APF reset intentionally asserts these release chains asynchronously.
# All functional reset consumers use the final local-clock release register.
set release_nodes [get_registers {ic|supervisor_release|release_pipe* ic|icb|bridge_release|release_pipe* ic|guest_release|release_pipe* ic|controller_release|release_pipe*}]
if {[get_collection_size $release_nodes] != 12} { error "Expected four preserved three-stage reset release chains" }
set_false_path -from [get_registers {ic|icb|reset_n}] -to $release_nodes

# PROVED-BY: tests/formal/reset_release/reset_release.sby
# Supervisor reset asserts the new fast-domain release chain asynchronously.
# Exempt only this reset synchronizer input, never MMIO payload/response paths.
set mmio_release [get_registers {ic|mmio_response|fast_release|release_pipe*}]
set mmio_reset_source [get_registers "ic|supervisor_release|release_pipe\[2\]"]
if {[get_collection_size $mmio_release] != 3 || [get_collection_size $mmio_reset_source] != 1} { error "Missing MMIO fast reset release chain" }
set_false_path -from $mmio_reset_source -to $mmio_release

# PROVED-BY: tests/formal/reset_release/reset_release.sby
# Functional CPU reset asserts only these preserved asynchronous clear pins.
# Never exempt release-chain data paths or final-stage CPU consumers.
set cpu_reset_clear [get_pins {ic|cpu_functional_release|release_pipe*|clrn}]
if {[get_collection_size $cpu_reset_clear] != 3} { error "Expected three functional CPU reset clear pins" }
set_false_path -to $cpu_reset_clear
