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

# PROVED-BY: tests/formal/ce_cadence/ce_cadence.sby (T80pa CEN = CEN_p & ~CEN_pol prevents consecutive active CEN edges when RESET_n == 1)
# Scoped strictly to internal CEN-gated T80 (u0) registers; excludes T80pa outer wrapper
# (WR_n/RD_n/MREQ_n/IORQ_n/DI_Reg/CEN_pol), raw CLK_n NMI detector (OldNMI_n/NMI_s — keeping CEN-gated NMICycle in t80_u0_regs), and external clk_sys paths.
set t80_u0_regs [remove_from_collection [get_registers {ic|cpu|u0|*}] [get_registers -nowarn {ic|cpu|u0|*OldNMI_n* ic|cpu|u0|*NMI_s*}]]
if {[get_collection_size $t80_u0_regs] == 0} { error "Missing T80 internal u0 registers" }
set_multicycle_path -from $t80_u0_regs -to $t80_u0_regs -setup 2
set_multicycle_path -from $t80_u0_regs -to $t80_u0_regs -hold 1

# PicoRV32 runs on mp1 outclk_2 (14 MHz PLL): ordinary single-cycle timing.

# PROVED-BY: tests/formal/ce_cadence/ce_cadence.sby (ce_wd1793 >= 2 clk_sys cycles via turbo[0]==1)
# Scoped strictly to ce-gated wd1793 internal registers; excludes raw clk_sys sbuf, edsk_rtl_0, layout_r*, and reset.
set wd_ce_from [get_registers -nowarn {ic|gen_disk_subsystem|wd1793|disk_track* ic|gen_disk_subsystem|wd1793|edsk_addr* ic|gen_disk_subsystem|wd1793|state[*] ic|gen_disk_subsystem|wd1793|wait_time[*]}]
set wd_ce_to   [get_registers -nowarn {ic|gen_disk_subsystem|wd1793|edsk_addr* ic|gen_disk_subsystem|wd1793|state[*] ic|gen_disk_subsystem|wd1793|wait_time[*]}]
if {[get_collection_size $wd_ce_from] > 0 && [get_collection_size $wd_ce_to] > 0} {
    set_multicycle_path -from $wd_ce_from -to $wd_ce_to -setup 2
    set_multicycle_path -from $wd_ce_from -to $wd_ce_to -hold 1
}

# PROVED-BY: tests/formal/ce_cadence/ce_cadence.sby (ce_u765 >= 2 clk_sys cycles via turbo[0]==1)
# Scoped strictly to ce-gated u765 internal registers; excludes raw clk_sys sbuf,
# image_track_offsets, buff_wait, img_mounted (i_current_sector_pos), and reset paths.
set u765_all  [get_registers -nowarn {ic|gen_disk_subsystem|u765|i_* ic|gen_disk_subsystem|u765|state[*] ic|gen_disk_subsystem|u765|pcn[*] ic|gen_disk_subsystem|u765|ncn[*] ic|gen_disk_subsystem|u765|status[*]}]
set u765_excl [get_registers -nowarn {ic|gen_disk_subsystem|u765|i_current_sector_pos*}]
set u765_ce_regs $u765_all
if {[get_collection_size $u765_all] > 0 && [get_collection_size $u765_excl] > 0} {
    set u765_ce_regs [remove_from_collection $u765_all $u765_excl]
}
if {[get_collection_size $u765_ce_regs] > 0} {
    set_multicycle_path -from $u765_ce_regs -to $u765_ce_regs -setup 2
    set_multicycle_path -from $u765_ce_regs -to $u765_ce_regs -hold 1
}

# Removed unsound legacy MCPs/false-paths after M0 Step 1 RTL audit (raw clk_sys/clk_aud updates):
# ic|tape|*, ic|wd1793|sbuf|*, ic|wd1793|edsk_rtl_0|*, ic|wd1793|layout_r*, ic|wd1793|s_seekerr,
# ic|u765|sbuf|*, ic|u765|image_track_offsets_rtl_0|*, ic|load, ic|turbosound|*.

# LEGACY-STATIC-CONFIG: queued for endpoint review at M0 structural map gate.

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
foreach prefix {ic|integration|transport|command_link|request_box ic|integration|transport|command_link|receipt_box ic|integration|transport|result_link|completed ic|integration|transport|result_link|release_command ic|integration|transport|drain_link ic|integration|pad|transfer ic|integration_updates|updates ic|audio_mixer|control_crossing|settings ic|u_savestate|u_wr_box ic|u_savestate|u_rd_box} {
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
set release_nodes [get_registers {ic|supervisor_release|release_pipe* ic|icb|bridge_release|release_pipe* ic|guest_release|release_pipe*}]
if {[get_collection_size $release_nodes] != 9} { error "Expected three preserved three-stage reset release chains" }
set_false_path -from [get_registers {ic|icb|reset_n}] -to $release_nodes
set gfx_56_release_nodes [get_registers {ic|gfx_56_release|release_pipe*}]
if {[get_collection_size $gfx_56_release_nodes] != 3} { error "Expected preserved gfx_56 three-stage reset release chain" }
set_false_path -from [get_registers {ic|icb|reset_n}] -to $gfx_56_release_nodes

# PROVED-BY: tests/formal/companion_slot_router/companion_slot_router.sby (latched bridge overflow synchronized into clk_pico)
set update_overflow_src [get_registers {ic|integration_updates|source_overflow}]
set update_overflow_dst [get_registers {ic|integration_updates|overflow_sync[0]}]
if {[get_collection_size $update_overflow_src] != 1 || [get_collection_size $update_overflow_dst] != 1} { error "Missing companion update overflow synchronizer" }
set_false_path -from $update_overflow_src -to $update_overflow_dst

# PROVED-BY: tests/formal/companion_guest_hold/companion_guest_hold.sby (guest hold reset release synchronizer)
set guest_hold_clear [get_pins {ic|integration|guest|control|guest_release|release_pipe*|clrn}]
if {[get_collection_size $guest_hold_clear] != 3} { error "Expected three guest-hold reset release clear pins" }
set_false_path -to $guest_hold_clear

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

# PROVED-BY: tests/formal/reset_release/reset_release.sby
# Audio domain reset release chains assert asynchronously via (!reset && audio_locked);
# exempt only async clear pins, keeping synchronous release_pipe[0]->[1]->[2] timed.
set audio_reset_clears [get_pins {ic|audio_mixer|sample_release|release_pipe*|clrn ic|audio_mixer|control_crossing|source_release|release_pipe*|clrn ic|audio_mixer|control_crossing|audio_release|release_pipe*|clrn ic|audio_mixer|sync_fifo|write_release|release_pipe*|clrn ic|audio_mixer|sync_fifo|read_release|release_pipe*|clrn ic|audio_mixer|sound_i2s|serial_release|release_pipe*|clrn}]
if {[get_collection_size $audio_reset_clears] != 18} { error "Expected six preserved three-stage audio reset release chains (18 clear pins)" }
set_false_path -to $audio_reset_clears

# PROVED-BY: tests/formal/reset_release/reset_release.sby (Altera dcfifo write_aclr_synch=ON 2-stage async-clear synchronizer)
# Exempt only the async clear pins of dcfifo's built-in wraclr synchronizer on clk_aud (56 MHz);
# synchronous dffe stages and FIFO pointers remain normally timed.
set audio_fifo_wraclr [get_pins {ic|audio_mixer|sync_fifo|dcfifo_component|auto_generated|wraclr|dffe*|clrn}]
if {[get_collection_size $audio_fifo_wraclr] != 2} { error "Expected two dcfifo wraclr async clear pins" }
set_false_path -to $audio_fifo_wraclr

# PROVED-BY: tests/formal/m4_save_cdc/m4_save_cdc.sby (independent 1-bit monotonic/latched flags synchronized via 3-stage synch_3 into clk_pico)
set m4_save_sync_dst [get_registers {ic|u_save_bram|u_sync_allcomplete|stage_1[0] ic|u_save_bram|u_sync_committed|stage_1[0]}]
if {[get_collection_size $m4_save_sync_dst] != 2} { error "Expected two m4_save_bram synch_3 stage_1[0] flops" }
set_false_path -from [get_clocks {clk_74a}] -to $m4_save_sync_dst

# PROVED-BY: tests/formal/reset_release/reset_release.sby (savestate clk_sys mailbox reset release)
set ss_reset_clear [get_pins {ic|u_savestate|u_ss_sys_release|release_pipe*|clrn}]
if {[get_collection_size $ss_reset_clear] != 3} { error "Expected three u_savestate reset release clear pins" }
set_false_path -to $ss_reset_clear

# PROVED-BY: tests/formal/savestate_cdc/savestate_cdc.sby (toggle-ack CDC + 3-stage synch_3 across clk_74a <-> clk_sys)
set ss_to_sys_sync [get_registers {ic|u_savestate|u_sync_start_req|stage_1[0] ic|u_savestate|u_sync_load_req|stage_1[0] ic|u_savestate|u_sync_wr_empty|stage_1[0]}]
set ss_to_74_src   [get_registers {ic|u_savestate|done_tgl_sys ic|u_savestate|rd_ack_tgl_sys}]
set ss_to_74_sync  [get_registers {ic|u_savestate|u_sync_done_tgl|stage_1[0] ic|u_savestate|u_sync_rd_ack|stage_1[0]}]
if {[get_collection_size $ss_to_sys_sync] != 3 || [get_collection_size $ss_to_74_src] != 2 || [get_collection_size $ss_to_74_sync] != 2} { error "Expected u_savestate synch_3 CDC endpoints" }
set_false_path -from [get_clocks {clk_74a}] -to $ss_to_sys_sync
set_false_path -from $ss_to_74_src -to $ss_to_74_sync
set ss_done_err_src [get_registers {ic|u_savestate|done_err_sys}]
set ss_done_dst     [get_registers {ic|u_savestate|savestate_start_ok ic|u_savestate|savestate_start_err ic|u_savestate|savestate_load_ok ic|u_savestate|savestate_load_err ic|u_savestate|cache_valid* ic|u_savestate|cache_tag0* ic|u_savestate|cache_tag1*}]
set ss_rd_tag_src   [get_registers {ic|u_savestate|rd_ack_tag_sys*}]
set ss_rd_tag_dst   [get_registers {ic|u_savestate|cache_valid* ic|u_savestate|cache_tag0* ic|u_savestate|cache_tag1*}]
if {[get_collection_size $ss_done_err_src] != 1 || [get_collection_size $ss_done_dst] < 20 || [get_collection_size $ss_rd_tag_src] == 0 || [get_collection_size $ss_rd_tag_dst] < 16} { error "Missing u_savestate held payload CDC nodes" }
set_max_delay -from $ss_done_err_src -to $ss_done_dst 20.000
set_min_delay -from $ss_done_err_src -to $ss_done_dst 0.000
set_max_delay -from $ss_rd_tag_src -to $ss_rd_tag_dst 20.000
set_min_delay -from $ss_rd_tag_src -to $ss_rd_tag_dst 0.000
