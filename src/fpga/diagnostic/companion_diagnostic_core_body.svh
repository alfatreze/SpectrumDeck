// SPDX-License-Identifier: MIT
// Body included by the APF-compatible diagnostic core. No guest hardware.
 wire pico,pixel,pixel90,supervisor_locked,pixel_locked;
 companion_diagnostic_clocks clocks(clk_74a,1'b0,pico,pixel,pixel90,supervisor_locked,pixel_locked);
 reg [3:0] cold_count=0;reg cold_ready=0;
 always @(posedge clk_74a)if(!cold_ready)begin cold_count<=cold_count+1'b1;if(&cold_count)cold_ready<=1;end
 wire br,sr,pr;
 reset_release bridge_release(clk_74a,cold_ready,br);
 reg [2:0] locks=0;reg startup_complete=0,clock_fault=0;
 always @(posedge clk_74a or negedge br)begin
  if(!br)begin locks<=0;startup_complete<=0;clock_fault<=0;end
  else begin
   locks<={locks[1:0],supervisor_locked && pixel_locked};
   if(locks[2])startup_complete<=1;
   if(startup_complete && !locks[2])clock_fault<=1;
  end
 end
 // Initial cold release may wait for PLLs. Lock loss never resets occupied state.
 reset_release cpu_release(pico,startup_complete,sr);
 reset_release pixel_release(pixel,startup_complete,pr);
 localparam STATIC_VALID=SLOT_CONFIGURED && TRANSPORT_WINDOW[23:6]!=0 && CATALOG_WINDOW[23:6]!=0 &&
  METADATA_WINDOW[23:6]!=0 && TRANSPORT_WINDOW[23:6]!=18'h04000 && CATALOG_WINDOW[23:6]!=18'h04000 &&
  METADATA_WINDOW[23:6]!=18'h04000 && TRANSPORT_WINDOW!=CATALOG_WINDOW && TRANSPORT_WINDOW!=METADATA_WINDOW &&
  CATALOG_WINDOW!=METADATA_WINDOW && BUFFER_BASE!=0 && BUFFER_BASE[1:0]==0 && BUFFER_BASE<=32'hffffff00 &&
  BUFFER_BASE[31:24]!=8'hf8 && ROM_FILE!="" && FONT_FILE!="";
 wire request_run,island_configured;
 wire healthy;assign healthy=startup_complete && !clock_fault && STATIC_VALID;
 assign bridge_endian_little=0;
 wire apf_rd,apf_wr;wire [31:0] apf_data;
 companion_diagnostic_bridge_mux read_mux(clk_74a,br,bridge_addr,bridge_rd,bridge_wr,apf_data,apf_rd,apf_wr,bridge_rd_data);
 wire accepted_bridge,actual_bridge_reset,target_idle,bridge_done,terminal_receipt;
 wire [197:0] accepted_packet,bridge_packet,front_packet;
 wire [31:0] bridge_ticket;wire bridge_companion,bridge_strobe;
 wire [15:0] bid,bhi;wire [31:0] boffset,bbase,blength,bparam,bresp;wire [5:0] bflags;
 assign {bid,boffset,bhi,bbase,blength,bflags,bparam,bresp}=bridge_packet;
 wire [2:0] bridge_error;
 wire [15:0] boot_write_id;
 wire slot_update,table_write,allcomplete;wire [15:0] update_id;wire [31:0] update_size,table_q;wire [9:0] table_address;
 companion_top_bridge_cmd bridge(
 .diagnostic_lifetime_reset_n(cold_ready),.diagnostic_terminal_receipt(terminal_receipt),
 .diagnostic_command_accepted(accepted_bridge),.diagnostic_command(accepted_packet),
 .diagnostic_bridge_reset_n(actual_bridge_reset),.diagnostic_target_idle(target_idle),
 .diagnostic_slot_update(slot_update),.diagnostic_slot_id(update_id),.diagnostic_slot_size(update_size),.diagnostic_table_write(table_write),
 .clk(clk_74a),.reset_n(request_run),.bridge_endian_little(bridge_endian_little),.bridge_addr(bridge_addr),
 .bridge_rd(apf_rd),.bridge_rd_data(apf_data),.bridge_wr(apf_wr),.bridge_wr_data(bridge_wr_data),
 .status_boot_done(startup_complete && STATIC_VALID),.status_setup_done(healthy),.status_running(request_run && healthy),
 .dataslot_requestread_ack(1'b1),.dataslot_requestread_ok(1'b0),
 .dataslot_requestwrite_id(boot_write_id),.dataslot_requestwrite_ack(1'b1),.dataslot_requestwrite_ok(STATIC_VALID && boot_write_id==CATALOG_SLOT),.dataslot_allcomplete(allcomplete),
 .savestate_supported(1'b0),.savestate_start_ack(1'b0),.savestate_load_ack(1'b0),
 .target_dataslot_read_s(bflags[5]),.target_dataslot_read_48_s(bflags[4]),.target_dataslot_write_s(bflags[3]),
 .target_dataslot_write_48_s(bflags[2]),.target_dataslot_getfile_s(bflags[1]),.target_dataslot_openfile_s(bflags[0]),
 .target_dataslot_id_s(bid),.target_dataslot_slotoffset_s(boffset),.target_dataslot_slotoffset_48_s(bhi),
 .target_dataslot_bridgeaddr_s(bbase),.target_dataslot_length_s(blength),.target_buffer_param_struct(bparam),.target_buffer_resp_struct(bresp),
 .i_clk_sync(pico),.supervisor_reset_n(sr),.i_write_strobe(bridge_strobe),.i_request_flag(1'b0),
 .target_dataslot_done(bridge_done),.target_dataslot_err(bridge_error),
 .datatable_addr(table_address),.datatable_q(table_q),.datatable_wren(1'b0),.datatable_data(32'b0));
 // Receipt is bound to the actual accepted tag, not a stale done/status level.
 // Contract: host completes payload writes before its terminal response and
 // never writes this payload again after completion. Hardware cannot prove that.
 reg receipt_valid;reg [31:0] receipt_ticket;
 always @(posedge clk_74a or negedge br)begin
  if(!br)begin receipt_valid<=0;receipt_ticket<=0;end
  else if(accepted_bridge)begin receipt_valid<=0;receipt_ticket<=bridge_ticket;end
  else if(terminal_receipt && bridge_companion)begin receipt_valid<=1;receipt_ticket<=bridge_ticket;end
 end
 wire host_finished=receipt_valid && receipt_ticket==bridge_ticket && bridge_companion;
 wire front_offer,grant,rejected,busy,accepted,rvalid,front_take,front_release,release_received,front_idle;
 wire [31:0] accepted_ticket,rticket,front_release_ticket;wire [8:0] rbytes;wire [2:0] rerror;
 wire [5:0] word_addr;wire [31:0] word_data;
 companion_transport_control #(.BUFFER_BASE(BUFFER_BASE)) transport(
 .supervisor_clk(pico),.supervisor_reset_n(sr),.bridge_clk(clk_74a),.bridge_reset_n(br),
 .legacy_offer(1'b0),.legacy_busy(1'b0),.legacy_packet(198'b0),
 .companion_offer(front_offer),.companion_packet(front_packet),.companion_grant(grant),.companion_rejected(rejected),.busy(busy),
 .accepted(accepted),.accepted_ticket(accepted_ticket),.bridge_strobe(bridge_strobe),.bridge_packet(bridge_packet),
 .bridge_accepted(accepted_bridge),.bridge_accepted_packet(accepted_packet),.bridge_target_idle(target_idle),
 .bridge_done(bridge_done),.bridge_error(bridge_error),.host_finished(host_finished),
 .bridge_wr(bridge_wr),.bridge_addr(bridge_addr),.bridge_wr_data(bridge_wr_data),
 .cpu_word_addr(word_addr),.cpu_word_data(word_data),.result_valid(rvalid),.result_take(front_take),
 .result_ticket(rticket),.result_bytes(rbytes),.result_error(rerror),.release_valid(front_release),
 .release_ticket(front_release_ticket),.release_received(release_received),.bridge_ticket(bridge_ticket),.bridge_companion(bridge_companion));
 wire [31:0] cpu_address,cpu_data;wire cpu_valid,cpu_ready,cpu_trap;wire [3:0] cpu_strobes;
 wire metadata_selected=STATIC_VALID && cpu_address[31:8]==METADATA_WINDOW;
 wire metadata_ready,metadata_error;wire [31:0] metadata_data;
 companion_diagnostic_catalog_metadata #(.SLOT_CONFIGURED(SLOT_CONFIGURED),.CATALOG_SLOT(CATALOG_SLOT)) metadata(
 .bridge_clk(clk_74a),.bridge_reset_n(br),.allcomplete(allcomplete),.table_write(table_write),.slot_update(slot_update),
 .update_id(update_id),.update_size(update_size),.table_address(table_address),.table_q(table_q),
 .cpu_clk(pico),.cpu_reset_n(sr),.bus_selected(metadata_selected),.bus_valid(cpu_valid),.bus_address(cpu_address[7:0]),
 .bus_write_strobes(cpu_strobes),.bus_ready(metadata_ready),.bus_error(metadata_error),.bus_read_data(metadata_data));
 wire cpu_running,decode_fault;
 companion_diagnostic_supervisor #(.TRANSPORT_WINDOW(TRANSPORT_WINDOW),.CATALOG_WINDOW(CATALOG_WINDOW),
 .BUFFER_BASE(BUFFER_BASE),.CLOCK_HZ(7000000),.PIXEL_HZ(12288000),.ROM_FILE(ROM_FILE),.FONT_FILE(FONT_FILE),.LIFECYCLE_CONTROL(1)) island(
 .pico(pico),.sr(sr && STATIC_VALID),.bridge_clk(clk_74a),.bridge_reset_n(br),.pixel_clk(pixel),.pixel_reset_n(pr),.pad_key(cont1_key),
 .request_run(request_run && healthy),.cpu_running(cpu_running),.configured(island_configured),
 .front_offer(front_offer),.front_packet(front_packet),.grant(grant),.rejected(rejected),.transport_busy(busy),
 .accepted(accepted),.accepted_ticket(accepted_ticket),.rvalid(rvalid),.rticket(rticket),.rbytes(rbytes),.rerror(rerror),
 .front_take(front_take),.front_release(front_release),.front_release_ticket(front_release_ticket),.release_received(release_received),
 .word_addr(word_addr),.word_data(word_data),.front_idle(front_idle),
 .extension_selected(metadata_selected),.extension_ready(metadata_ready),.extension_data(metadata_data),
 .cpu_address(cpu_address),.cpu_data(cpu_data),.cpu_valid(cpu_valid),.cpu_ready(cpu_ready),.cpu_trap(cpu_trap),.cpu_strobes(cpu_strobes),
 .decode_fault(decode_fault),.video_rgb(video_rgb),.video_de(video_de),.video_hs(video_hs),.video_vs(video_vs),.video_skip(video_skip));
 assign video_rgb_clock=pixel;assign video_rgb_clock_90=pixel90;assign audio_mclk=pixel;
 companion_diagnostic_silence silence(pixel,pr,audio_lrck,audio_dac);
