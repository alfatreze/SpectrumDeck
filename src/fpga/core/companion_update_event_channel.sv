// SPDX-License-Identifier: MIT
// APF 008A EXECUTION event to supervisor, independent of command status epochs.
// One bridge pending record plus one held CDC record. Full queue preserves the
// previous record and latches overflow; never silently replaces an event.
// Host cannot be backpressured here. Parent must fail closed on overflow and
// require a new known metadata acquisition before guest launch. Joint reset.
module companion_update_event_channel(
 input wire bridge_clk,bridge_reset_n,event_valid,input wire [15:0] event_slot,
 input wire [31:0] event_size,input wire cpu_clk,cpu_reset_n,event_take,
 output wire update_valid,output wire [15:0] update_slot,output wire [31:0] update_size,
 output wire overflow
);
 reg pending,source_overflow;reg [47:0] packet;
 wire ready;
 (* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED", preserve *) reg [2:0] overflow_sync;
 assign overflow=overflow_sync[2];
 always @(posedge bridge_clk or negedge bridge_reset_n)begin
  if(!bridge_reset_n)begin pending<=0;source_overflow<=0;packet<=0;end
  else begin
   if(pending && ready)pending<=0;
   if(event_valid)begin
    if(!pending || ready)begin pending<=1;packet<={event_slot,event_size};end
    else source_overflow<=1;
   end
  end
 end
 always @(posedge cpu_clk or negedge cpu_reset_n)
  if(!cpu_reset_n)overflow_sync<=0;
  else overflow_sync<={overflow_sync[1:0],source_overflow};
 cdc_mailbox #(.WIDTH(48)) updates(bridge_clk,bridge_reset_n,pending,ready,packet,
  cpu_clk,cpu_reset_n,update_valid,event_take,{update_slot,update_size});
`ifdef FORMAL
`include "companion_update_event_channel_formal.svh"
`endif
endmodule
