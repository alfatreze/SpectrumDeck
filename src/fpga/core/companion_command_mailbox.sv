// SPDX-License-Identifier: MIT
// Tagged command crossing for diagnostic preparation; not wired to core_top.
// Ticket/owner/descriptor cross as one held bundle. A bridge consumer asserts
// accept only for actual command acceptance and only while accept_ready. The
// supervisor holds source_valid until received, then lowers it to drain receipt.
// Joint reset assertion and physical bundled-data max/min constraints required.
module companion_command_mailbox(
 input wire supervisor_clk,supervisor_reset_n,bridge_clk,bridge_reset_n,
 input wire source_valid,input wire [197:0] source_command,
 input wire [31:0] source_ticket,input wire source_companion,
 output wire received,source_idle,
 output wire bridge_valid,output wire [197:0] bridge_command,
 output wire [31:0] bridge_ticket,output wire bridge_companion,
 input wire bridge_accept,output wire accept_ready
);
 reg submitted;reg [32:0] active_tag;
 wire command_ready,receipt_valid;wire [32:0] receipt_tag;
 wire [230:0] command;
 wire send=source_valid && !submitted;
 wire accept=bridge_valid && bridge_accept && accept_ready;
 assign {bridge_companion,bridge_ticket,bridge_command}=command;
 assign received=receipt_valid && receipt_tag==active_tag;
 assign source_idle=command_ready && !receipt_valid && !submitted;
 always @(posedge supervisor_clk or negedge supervisor_reset_n)begin
  if(!supervisor_reset_n)begin submitted<=0;active_tag<=0;end
  else begin
   if(!source_valid)submitted<=0;
   if(send && command_ready)begin submitted<=1;active_tag<={source_companion,source_ticket};end
  end
 end
 cdc_mailbox #(.WIDTH(231)) request_box(
  .src_clk(supervisor_clk),.src_reset_n(supervisor_reset_n),.src_valid(send),.src_ready(command_ready),
  .src_data({source_companion,source_ticket,source_command}),
  .dst_clk(bridge_clk),.dst_reset_n(bridge_reset_n),.dst_valid(bridge_valid),.dst_ready(accept),.dst_data(command));
 cdc_mailbox #(.WIDTH(33)) receipt_box(
  .src_clk(bridge_clk),.src_reset_n(bridge_reset_n),.src_valid(accept),.src_ready(accept_ready),
  .src_data({bridge_companion,bridge_ticket}),
  .dst_clk(supervisor_clk),.dst_reset_n(supervisor_reset_n),.dst_valid(receipt_valid),.dst_ready(!source_valid),.dst_data(receipt_tag));
endmodule
