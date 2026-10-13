// SPDX-License-Identifier: MIT
// Reusable diagnostic supervisor island; no APF wrapper, PLL or physical pins.
// Parent supplies locally released resets belonging to one joint drained
// lifetime, coherent bridge-domain PAD word and real broker/result/RAM ports.
// Explicit windows/initializers/clocks required. Extension bus is a serialized
// parent-owned peripheral boundary, used only for markers in the native proof.
module companion_diagnostic_supervisor #(
 parameter [23:0] TRANSPORT_WINDOW=0,CATALOG_WINDOW=0,
 parameter [31:0] BUFFER_BASE=0,
 parameter integer CLOCK_HZ=0,PIXEL_HZ=0,LIFECYCLE_CONTROL=0,
 parameter ROM_FILE="",FONT_FILE=""
)(
 input wire pico,sr,bridge_clk,bridge_reset_n,pixel_clk,pixel_reset_n,
 input wire [31:0] pad_key,
 input wire request_run,output wire cpu_running,admission_allowed,quiescent,
 output wire configured,
 output wire front_offer,output wire [197:0] front_packet,
 input wire grant,rejected,transport_busy,accepted,input wire [31:0] accepted_ticket,
 input wire rvalid,input wire [31:0] rticket,input wire [8:0] rbytes,input wire [2:0] rerror,
 output wire front_take,front_release,output wire [31:0] front_release_ticket,input wire release_received,
 output wire [5:0] word_addr,input wire [31:0] word_data,
 output wire front_idle,
 input wire extension_selected,extension_ready,input wire [31:0] extension_data,
 output wire [31:0] cpu_address,cpu_data,output wire cpu_valid,cpu_ready,cpu_trap,
 output wire [3:0] cpu_strobes,output reg decode_fault,
 output wire [95:0] visible,output wire [1519:0] visible_titles,
 output wire [23:0] video_rgb,output wire video_de,video_hs,video_vs,video_skip
);
 wire clock_configured;wire [31:0] milliseconds;
 wire bus_ready,bus_error,bus_submit,bus_cancel,bus_ack;wire [31:0] bus_rdata,bus_ack_ticket;
 wire [15:0] bus_slot;wire [47:0] bus_offset;wire [8:0] bus_bytes;
 wire read_request,read_consume,read_ready,read_valid,read_failed;wire [8:0] read_offset;
 wire [31:0] read_ticket;wire [7:0] read_data;
 wire front_ready,front_flight,front_failed,front_status;
 wire [31:0] front_ticket;wire [8:0] front_bytes;wire [2:0] front_error;
 wire presentation_ready,presentation_error,publish,publish_ready,display_configured;
 wire [31:0] presentation_data,sampled_key;wire [95:0] packet_status;wire [1519:0] packet_titles;
 wire windows_valid=TRANSPORT_WINDOW[23:6]!=0 && CATALOG_WINDOW[23:6]!=0 && TRANSPORT_WINDOW!=CATALOG_WINDOW &&
   TRANSPORT_WINDOW[23:6]!=18'h04000 && CATALOG_WINDOW[23:6]!=18'h04000;
 assign configured=windows_valid && BUFFER_BASE!=0 && BUFFER_BASE[1:0]==0 && BUFFER_BASE<=32'hffffff00 &&
   ROM_FILE!="" && FONT_FILE!="" && clock_configured && display_configured;
 wire lifecycle_cancel;
 generate if(LIFECYCLE_CONTROL)begin:managed_lifetime
  companion_diagnostic_lifecycle lifecycle(pico,sr,request_run,
   front_idle && !read_request && !read_valid && !publish,cpu_running,admission_allowed,lifecycle_cancel,quiescent,bridge_clk,bridge_reset_n);
 end else begin:unmanaged_lifetime
  assign cpu_running=1'b1;assign admission_allowed=1'b1;assign lifecycle_cancel=1'b0;assign quiescent=front_idle;
 end endgenerate
 wire cpu_reset_n=sr && configured && cpu_running;
 wire rom_selected=cpu_address[31:14]==18'h00000;
 wire ram_selected=cpu_address[31:14]==18'h04000;
 wire cpu_selected=windows_valid && cpu_address[31:8]==TRANSPORT_WINDOW;
 wire presentation_selected=windows_valid && cpu_address[31:8]==CATALOG_WINDOW;
 wire internal_selected=rom_selected || ram_selected || cpu_selected || presentation_selected;
 wire [31:0] rom_data,ram_data;
 reg memory_ready;
 always @(posedge pico or negedge sr)begin
  if(!sr)begin memory_ready<=0;decode_fault<=0;end
  else begin
   memory_ready<=cpu_valid && !memory_ready;
   if(cpu_valid && !internal_selected && !extension_selected)decode_fault<=1;
  end
 end
 assign cpu_ready=cpu_selected?bus_ready:presentation_selected?presentation_ready:
  (rom_selected || ram_selected)?memory_ready:extension_selected?extension_ready:memory_ready;
 wire [31:0] cpu_read_data=rom_selected?rom_data:ram_selected?ram_data:presentation_selected?presentation_data:
  cpu_selected?bus_rdata:extension_selected?extension_data:32'b0;
    sprom #(.aw(12),.dw(32),.MEM_INIT_FILE(ROM_FILE)) rom(pico,~sr,cpu_valid&&rom_selected,1'b1,cpu_address[13:2],rom_data);
    for(genvar bank=0;bank<4;bank=bank+1)begin:workram
     spram #(.aw(12),.dw(8)) ram(pico,~sr,cpu_valid&&ram_selected,cpu_strobes[bank],1'b1,cpu_address[13:2],cpu_data[bank*8+:8],ram_data[bank*8+:8]);
    end
    picorv32 #(.COMPRESSED_ISA(0),.ENABLE_MUL(0),.ENABLE_DIV(0)) cpu(.clk(pico),.resetn(cpu_reset_n),.trap(cpu_trap),
      .mem_valid(cpu_valid),.mem_ready(cpu_ready),.mem_addr(cpu_address),.mem_wdata(cpu_data),.mem_wstrb(cpu_strobes),.mem_rdata(cpu_read_data),.irq(32'b0));
    companion_diagnostic_pad pad(bridge_clk,bridge_reset_n,pad_key,pico,sr,sampled_key);
    companion_catalog_bus presentation(pico,sr,presentation_selected,cpu_valid,cpu_address[7:0],cpu_data,cpu_strobes,
      presentation_ready,presentation_data,presentation_error,sampled_key,display_configured,publish_ready,publish,packet_status,packet_titles);
    companion_catalog_display #(.PIXEL_HZ(PIXEL_HZ),.FONT_FILE(FONT_FILE)) display(
      .supervisor_clk(pico),.supervisor_reset_n(sr),.pixel_clk(pixel_clk),.pixel_reset_n(pixel_reset_n),
      .publish_valid(publish),.publish_ready(publish_ready),.publish_status(packet_status),.publish_titles(packet_titles),.visible_titles(visible_titles),.visible_status(visible),
      .configured(display_configured),.video_rgb(video_rgb),.video_de(video_de),.video_hs(video_hs),.video_vs(video_vs),.video_skip(video_skip));
    companion_diagnostic_bus bus(pico,sr,cpu_selected,cpu_valid,cpu_address[7:0],cpu_data,cpu_strobes,bus_ready,bus_rdata,bus_error,
     bus_submit,front_ready && admission_allowed,bus_slot,bus_offset,bus_bytes,front_idle,front_flight,front_failed,front_status,
     front_ticket,front_bytes,front_error,bus_cancel,bus_ack,bus_ack_ticket,
     read_request,read_ready,read_ticket,read_offset,read_valid,read_consume,read_data,read_failed,clock_configured,milliseconds);
    companion_supervisor_adapter #(.BUFFER_BASE(BUFFER_BASE)) frontend(
     .clk(pico),.reset_n(sr),.submit_valid(bus_submit && admission_allowed),.submit_ready(front_ready),
     .submit_slot(bus_slot),.submit_offset(bus_offset),.submit_bytes(bus_bytes),
     .offer(front_offer),.packet(front_packet),.grant(grant),.rejected(rejected),.transport_busy(transport_busy),
     .accepted(accepted),.accepted_ticket(accepted_ticket),.in_flight(front_flight),.submit_failed(front_failed),.idle(front_idle),
     .result_valid(rvalid),.result_ticket(rticket),.result_bytes(rbytes),.result_error(rerror),
     .status_valid(front_status),.status_ticket(front_ticket),.status_bytes(front_bytes),.status_error(front_error),
     .cancel(bus_cancel || lifecycle_cancel),.ack_valid(bus_ack),.ack_ticket(bus_ack_ticket),
     .result_take(front_take),.release_valid(front_release),.release_ticket(front_release_ticket),.release_received(release_received),
     .read_valid(read_request),.read_ready(read_ready),.read_ticket(read_ticket),.read_offset(read_offset),
     .read_response_valid(read_valid),.read_response_take(read_consume),.read_data(read_data),.read_error(read_failed),
     .ram_word_addr(word_addr),.ram_word_data(word_data));

    companion_millisecond_clock #(.CLOCK_HZ(CLOCK_HZ)) timebase(pico,sr,clock_configured,milliseconds);
endmodule
