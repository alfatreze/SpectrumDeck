package require ::quartus::project
package require ::quartus::sta
project_open ap_core
create_timing_netlist -post_map
read_sdc
update_timing_netlist
set requested {aux_scl aux_sda bist bridge_1wire bridge_spiclk bridge_spimiso bridge_spimosi bridge_spiss cart_pin30_pwroff_reset cart_tran_bank0[4] cart_tran_bank0[5] cart_tran_bank0[6] cart_tran_bank0[7] cart_tran_bank0_dir cart_tran_bank1[0] cart_tran_bank1[1] cart_tran_bank1[2] cart_tran_bank1[3] cart_tran_bank1[4] cart_tran_bank1[5] cart_tran_bank1[6] cart_tran_bank1[7] cart_tran_bank1_dir cart_tran_bank2[0] cart_tran_bank2[1] cart_tran_bank2[2] cart_tran_bank2[3] cart_tran_bank2[4] cart_tran_bank2[5] cart_tran_bank2[6] cart_tran_bank2[7] cart_tran_bank2_dir cart_tran_bank3[0] cart_tran_bank3[1] cart_tran_bank3[2] cart_tran_bank3[3] cart_tran_bank3[4] cart_tran_bank3[5] cart_tran_bank3[6] cart_tran_bank3[7] cart_tran_bank3_dir cart_tran_pin30 cart_tran_pin30_dir cart_tran_pin31 cart_tran_pin31_dir cram0_a[16] cram0_a[17] cram0_a[18] cram0_a[19] cram0_a[20] cram0_a[21] cram0_adv_n cram0_ce0_n cram0_ce1_n cram0_clk cram0_cre cram0_dq[0] cram0_dq[10] cram0_dq[11] cram0_dq[12] cram0_dq[13] cram0_dq[14] cram0_dq[15] cram0_dq[1] cram0_dq[2] cram0_dq[3] cram0_dq[4] cram0_dq[5] cram0_dq[6] cram0_dq[7] cram0_dq[8] cram0_dq[9] cram0_lb_n cram0_oe_n cram0_ub_n cram0_we_n cram1_a[16] cram1_a[17] cram1_a[18] cram1_a[19] cram1_a[20] cram1_a[21] cram1_adv_n cram1_ce0_n cram1_ce1_n cram1_clk cram1_cre cram1_dq[0] cram1_dq[10] cram1_dq[11] cram1_dq[12] cram1_dq[13] cram1_dq[14] cram1_dq[15] cram1_dq[1] cram1_dq[2] cram1_dq[3] cram1_dq[4] cram1_dq[5] cram1_dq[6] cram1_dq[7] cram1_dq[8] cram1_dq[9] cram1_lb_n cram1_oe_n cram1_ub_n cram1_we_n dbg_tx dram_a[0] dram_a[10] dram_a[11] dram_a[12] dram_a[1] dram_a[2] dram_a[3] dram_a[4] dram_a[5] dram_a[6] dram_a[7] dram_a[8] dram_a[9] dram_ba[0] dram_ba[1] dram_cas_n dram_cke dram_clk dram_dq[0] dram_dq[10] dram_dq[11] dram_dq[12] dram_dq[13] dram_dq[14] dram_dq[15] dram_dq[1] dram_dq[2] dram_dq[3] dram_dq[4] dram_dq[5] dram_dq[6] dram_dq[7] dram_dq[8] dram_dq[9] dram_dqm[0] dram_dqm[1] dram_ras_n dram_we_n port_ir_rx_disable port_ir_tx port_tran_sck port_tran_sck_dir port_tran_sd port_tran_sd_dir port_tran_si port_tran_si_dir port_tran_so port_tran_so_dir scal_auddac scal_audlrck scal_audmclk scal_clk scal_de scal_hs scal_skip scal_vid[0] scal_vid[10] scal_vid[11] scal_vid[1] scal_vid[2] scal_vid[3] scal_vid[4] scal_vid[5] scal_vid[6] scal_vid[7] scal_vid[8] scal_vid[9] scal_vs sram_a[0] sram_a[10] sram_a[11] sram_a[12] sram_a[13] sram_a[14] sram_a[15] sram_a[16] sram_a[1] sram_a[2] sram_a[3] sram_a[4] sram_a[5] sram_a[6] sram_a[7] sram_a[8] sram_a[9] sram_dq[0] sram_dq[10] sram_dq[11] sram_dq[12] sram_dq[13] sram_dq[14] sram_dq[15] sram_dq[1] sram_dq[2] sram_dq[3] sram_dq[4] sram_dq[5] sram_dq[6] sram_dq[7] sram_dq[8] sram_dq[9] sram_lb_n sram_oe_n sram_ub_n sram_we_n user1 vpll_feed}
set seen {}
set report [open {/tmp/spectrumdeck-io-review-recovery-20261011/fanins.tsv} w]
puts $report "port	fanin_count	fanin_sample"
foreach_in_collection port [get_ports *] {
 set name [get_node_info -name $port]
 if {[lsearch -exact $requested $name] < 0} {continue}
 lappend seen $name
 set target [get_ports $name]
 if {[get_collection_size $target] != 1} {error "Unexpected port collection: $name"}
 set fanins [get_fanins $target]
 set sample {}
 foreach_in_collection node $fanins {
  if {[llength $sample] < 20} {lappend sample [get_node_info -name $node]}
 }
 puts $report "$name	[get_collection_size $fanins]	[join $sample ,]"
}
close $report
if {[lsort $requested] ne [lsort $seen]} {error "Missing or duplicated mapped coverage ports"}
delete_timing_netlist
project_close
