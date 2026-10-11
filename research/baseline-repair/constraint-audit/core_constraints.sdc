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

# Keep all outputs derived from clk_74a related, including 112/56 MHz.
# Independent board/bridge clock families remain asynchronous.
# Quartus Lite SDC 1.5 requires explicit generated-clock family patterns.
set_clock_groups -asynchronous \
 -group {bridge_spiclk} \
 -group {clk_74a ic|mp1|* core_top:ic|ce_7mp core_top:ic|pix_clk core_top:ic|pix_clk_90} \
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
set_multicycle_path -to   {ic|u765|i_*} -setup 2
set_multicycle_path -to   {ic|u765|i_*} -hold 1
set_multicycle_path -to   {ic|u765|i_*[*]} -setup 2
set_multicycle_path -to   {ic|u765|i_*[*]} -hold 1
set_multicycle_path -to   {ic|u765|pcn[*]} -setup 2
set_multicycle_path -to   {ic|u765|pcn[*]} -hold 1
set_multicycle_path -to   {ic|u765|ncn[*]} -setup 2
set_multicycle_path -to   {ic|u765|ncn[*]} -hold 1
set_multicycle_path -to   {ic|u765|state[*]} -setup 2
set_multicycle_path -to   {ic|u765|state[*]} -hold 1
set_multicycle_path -to   {ic|u765|status[*]} -setup 2
set_multicycle_path -to   {ic|u765|status[*]} -hold 1
set_multicycle_path -to   {ic|u765|i_rpm_time[*][*][*]} -setup 8
set_multicycle_path -to   {ic|u765|i_rpm_time[*][*][*]} -hold 7

set_multicycle_path -from {ic|load} -setup 2
set_multicycle_path -from {ic|load} -hold 1

set_multicycle_path -to   {ic|turbosound|*} -setup 2
set_multicycle_path -to   {ic|turbosound|*} -hold 1
set_multicycle_path -to   {ic|saa1099|*} -setup 2
set_multicycle_path -to   {ic|saa1099|*} -hold 1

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



