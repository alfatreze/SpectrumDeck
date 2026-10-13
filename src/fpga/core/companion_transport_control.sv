// SPDX-License-Identifier: MIT
// Isolated diagnostic composition. Bind bridge_* observations to exported
// companion_core_bridge_cmd ports in clk_74a, never to supervisor-domain flags.
// host_finished must belong to this accepted command epoch and mean no further
// host payload writes; local target idle alone cannot establish that contract.
// Both resets assert jointly and release locally. No occupied local reset.
// Legacy producers must submit through this broker, and legacy_busy must cover
// their entire external disk/ROM lifetime. This module does not prove those
// external contracts or allocate a production slot/MMIO/payload window.
module companion_transport_control #(parameter [31:0] BUFFER_BASE=0)(
 input wire supervisor_clk,supervisor_reset_n,bridge_clk,bridge_reset_n,
 input wire legacy_offer,legacy_busy,input wire [197:0] legacy_packet,
 input wire companion_offer,input wire [197:0] companion_packet,
 output wire legacy_grant,companion_grant,companion_rejected,busy,
 output wire accepted,output wire [31:0] accepted_ticket,output wire ticket_exhausted,
 output wire bridge_strobe,output wire [197:0] bridge_packet,
 input wire bridge_accepted,input wire [197:0] bridge_accepted_packet,
 input wire bridge_target_idle,bridge_done,input wire [2:0] bridge_error,
 input wire host_finished,
 input wire bridge_wr,input wire [31:0] bridge_addr,bridge_wr_data,
 input wire [5:0] cpu_word_addr,output wire [31:0] cpu_word_data,
 output wire result_valid,input wire result_take,
 output wire [31:0] result_ticket,output wire [8:0] result_bytes,output wire [2:0] result_error,
 input wire release_valid,input wire [31:0] release_ticket,
 output wire release_received,stale_release,
 output wire command_idle,drain_ready,drain_valid,bridge_owned,payload_complete,
 output wire [31:0] bridge_ticket,output wire bridge_companion
);
 wire strobe,received,owner,valid,accept_ready;
 wire [197:0] packet;wire [31:0] reserved;
 wire [32:0] drain_message;
 wire drained=drain_valid && drain_message=={owner,owner?accepted_ticket:32'b0} && command_idle;
 companion_command_broker #(.BUFFER_BASE(BUFFER_BASE)) broker(
  supervisor_clk,supervisor_reset_n,legacy_offer,legacy_busy,legacy_packet,companion_offer,companion_packet,
  legacy_grant,companion_grant,companion_rejected,strobe,packet,received,
  result_valid && result_ticket==(owner?accepted_ticket:32'b0),drained,
  busy,owner,accepted,accepted_ticket,ticket_exhausted,reserved);
 companion_command_mailbox command_link(supervisor_clk,supervisor_reset_n,bridge_clk,bridge_reset_n,
  strobe,packet,reserved,owner,received,command_idle,valid,bridge_packet,bridge_ticket,bridge_companion,
  bridge_accepted,accept_ready);
 assign bridge_strobe=valid && accept_ready;
 // Capture the accepted tag; do not rely on a later packet to identify ownership.
 reg [32:0] owned_tag;
 always @(posedge bridge_clk or negedge bridge_reset_n)
  if(!bridge_reset_n)owned_tag<=0;
  else if(bridge_accepted)owned_tag<={bridge_companion,bridge_ticket};
 wire payload_owned,payload_ready,payload_rejected,bridge_release,status_ready;
 wire [8:0] payload_bytes;wire [2:0] payload_error;
 wire local_drained=bridge_target_idle && bridge_done && host_finished;
 companion_payload_buffer #(.BUFFER_BASE(BUFFER_BASE)) payload(bridge_clk,bridge_reset_n,
  bridge_accepted && bridge_companion,bridge_accepted_packet[78:70],payload_ready,payload_owned,payload_complete,
  bridge_done,bridge_error,bridge_release,local_drained,bridge_wr,bridge_addr,bridge_wr_data,
  supervisor_clk,cpu_word_addr,cpu_word_data,payload_bytes,payload_error,payload_rejected);
 reg legacy_owned,legacy_release_pending;
 always @(posedge bridge_clk or negedge bridge_reset_n)begin
  if(!bridge_reset_n)begin legacy_owned<=0;legacy_release_pending<=0;end
  else begin
   if(bridge_accepted && !bridge_companion)begin legacy_owned<=1;legacy_release_pending<=0;end
   if(legacy_owned && bridge_release)legacy_release_pending<=1;
   if(legacy_owned && (legacy_release_pending || bridge_release) && local_drained)begin
    legacy_owned<=0;legacy_release_pending<=0;end
  end
 end
 assign bridge_owned=payload_owned || legacy_owned;
 companion_payload_mailbox result_link(bridge_clk,bridge_reset_n,supervisor_clk,supervisor_reset_n,
  bridge_owned,owned_tag[32]?payload_complete:bridge_done,owned_tag[31:0],
  owned_tag[32]?payload_bytes:9'b0,owned_tag[32]?payload_error:bridge_error,
  status_ready,result_valid,result_take,result_ticket,result_bytes,result_error,
  release_valid,release_ticket,release_received,bridge_release,stale_release);
 reg was_owned,drain_pending;reg [32:0] drain_tag;
 wire send_drain=drain_pending && status_ready && local_drained;
 always @(posedge bridge_clk or negedge bridge_reset_n)begin
  if(!bridge_reset_n)begin was_owned<=0;drain_pending<=0;drain_tag<=0;end
  else begin
   was_owned<=bridge_owned;
   if(was_owned && !bridge_owned)begin drain_pending<=1;drain_tag<=owned_tag;end
   if(send_drain && drain_ready)drain_pending<=0;
  end
 end
 cdc_mailbox #(.WIDTH(33)) drain_link(bridge_clk,bridge_reset_n,send_drain,drain_ready,drain_tag,
  supervisor_clk,supervisor_reset_n,drain_valid,!busy,drain_message);
endmodule
