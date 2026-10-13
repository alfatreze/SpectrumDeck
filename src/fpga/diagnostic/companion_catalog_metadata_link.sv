// Coalesces bridge-domain metadata to the latest complete snapshot.
// Epoch gaps are intentional; this is not a queue of every reload event.
module companion_catalog_metadata_link (
 input wire bridge_clk, bridge_reset_n, changed, resolved, present, duplicate,
 input wire [47:0] size_bytes,
 input wire [31:0] epoch,
 input wire cpu_clk, cpu_reset_n,
 output reg cpu_resolved, cpu_present, cpu_duplicate,
 output reg [47:0] cpu_size_bytes,
 output reg [31:0] cpu_epoch
);
 reg pending;reg [82:0] latest;
 wire ready,valid;wire [82:0] packet;
 cdc_mailbox #(.WIDTH(83)) crossing(
 .src_clk(bridge_clk),.src_reset_n(bridge_reset_n),
 .src_valid(pending),.src_ready(ready),.src_data(latest),
 .dst_clk(cpu_clk),.dst_reset_n(cpu_reset_n),
 .dst_valid(valid),.dst_ready(1'b1),.dst_data(packet));
 always @(posedge bridge_clk or negedge bridge_reset_n) begin
  if(!bridge_reset_n)begin pending<=0;latest<=0;end
  else if(changed)begin pending<=1;latest<={resolved,present,duplicate,size_bytes,epoch};end
  else if(pending && ready)pending<=0;
 end
 always @(posedge cpu_clk or negedge cpu_reset_n)begin
  if(!cpu_reset_n)begin cpu_resolved<=0;cpu_present<=0;cpu_duplicate<=0;cpu_size_bytes<=0;cpu_epoch<=0;end
  else if(valid){cpu_resolved,cpu_present,cpu_duplicate,cpu_size_bytes,cpu_epoch}<=packet;
 end
endmodule
