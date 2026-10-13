// SPDX-License-Identifier: MIT
// Isolated preparation interface; not instantiated by the production core.
// Both resets assert together, release locally; never locally reset an owned
// APF command. Existing cdc_mailbox bundled-data timing constraints are required.
// A broker must prevent another accepted command until payload/result/release
// lifetimes drain; bridge_ticket identifies that accepted command, never an
// unaccepted CPU request. Completion/count/error remain held while owned.
module companion_payload_mailbox(
 input wire bridge_clk,bridge_reset_n,supervisor_clk,supervisor_reset_n,
 input wire bridge_owned,bridge_complete,
 input wire [31:0] bridge_ticket,
 input wire [8:0] bridge_bytes,input wire [2:0] bridge_error,
 output wire result_channel_ready,
 output wire result_valid,input wire result_take,
 output wire [31:0] result_ticket,output wire [8:0] result_bytes,output wire [2:0] result_error,
 input wire release_valid,input wire [31:0] release_ticket,
 output wire release_received,
 output wire bridge_release,output wire stale_release
);
 reg reported,release_submitted;
 wire result_ready,release_ready,release_message_valid;
 wire [43:0] result_message;
 wire [31:0] release_message;
 wire send_result=bridge_owned && bridge_complete && !reported;
 wire send_release=release_valid && !release_submitted;
 assign result_channel_ready=result_ready;
 assign {result_ticket,result_bytes,result_error}=result_message;
 assign release_received=release_submitted && release_ready;
 assign bridge_release=release_message_valid && bridge_owned && release_message==bridge_ticket;
 assign stale_release=release_message_valid && (!bridge_owned || release_message!=bridge_ticket);
 always @(posedge bridge_clk or negedge bridge_reset_n)begin
  if(!bridge_reset_n)reported<=0;
  else if(!bridge_owned)reported<=0;
  else if(send_result && result_ready)reported<=1;
 end
 always @(posedge supervisor_clk or negedge supervisor_reset_n)begin
  if(!supervisor_reset_n)release_submitted<=0;
  else begin
   if(!release_valid)release_submitted<=0;
   if(send_release && release_ready)release_submitted<=1;
  end
 end
 cdc_mailbox #(.WIDTH(44)) completed (
  .src_clk(bridge_clk),.src_reset_n(bridge_reset_n),.src_valid(send_result),.src_ready(result_ready),
  .src_data({bridge_ticket,bridge_bytes,bridge_error}),
  .dst_clk(supervisor_clk),.dst_reset_n(supervisor_reset_n),.dst_valid(result_valid),.dst_ready(result_take),.dst_data(result_message));
 cdc_mailbox #(.WIDTH(32)) release_command (
  .src_clk(supervisor_clk),.src_reset_n(supervisor_reset_n),.src_valid(send_release),.src_ready(release_ready),.src_data(release_ticket),
  .dst_clk(bridge_clk),.dst_reset_n(bridge_reset_n),.dst_valid(release_message_valid),.dst_ready(1'b1),.dst_data(release_message));
endmodule
