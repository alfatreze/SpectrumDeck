// SPDX-License-Identifier: MIT
// APF receiver holds a coherent complete key word in bridge_clk. Coalesce
// changes while busy; preserve type bits with buttons in the same CDC bundle.
// Joint reset and physical bundled-data constraints are required.
module companion_diagnostic_pad(
 input wire bridge_clk,bridge_reset_n,input wire [31:0] pad_key,
 input wire supervisor_clk,supervisor_reset_n,output reg [31:0] sampled_key
);
 reg [31:0] sent_key;wire ready,valid;wire [31:0] payload;
 cdc_mailbox #(.WIDTH(32)) transfer(
  .src_clk(bridge_clk),.src_reset_n(bridge_reset_n),.src_valid(pad_key!=sent_key),
  .src_ready(ready),.src_data(pad_key),.dst_clk(supervisor_clk),.dst_reset_n(supervisor_reset_n),
  .dst_valid(valid),.dst_ready(1'b1),.dst_data(payload));
 always @(posedge bridge_clk or negedge bridge_reset_n)
  if(!bridge_reset_n)sent_key<=0;else if(ready && pad_key!=sent_key)sent_key<=pad_key;
 always @(posedge supervisor_clk or negedge supervisor_reset_n)
  if(!supervisor_reset_n)sampled_key<=0;else if(valid)sampled_key<=payload;
endmodule
