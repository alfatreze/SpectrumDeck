// SPDX-License-Identifier: MIT
// Relative read-only metadata ABI1. Parent selects an explicit window.
// Reading FLAGS latches the entire CPU-domain snapshot for subsequent fields.
// One owner, aligned fullword reads; held valid must deassert after ready.
module companion_catalog_metadata_bus(
 input wire clk,reset_n,selected,mem_valid,
 input wire [7:0] address,input wire [3:0] write_strobes,
 input wire configured,resolved,present,duplicate,
 input wire [47:0] size_bytes,input wire [31:0] epoch,
 output reg mem_ready,bus_error,output reg [31:0] read_data
);
 reg held;reg [31:0] saved_epoch;reg [47:0] saved_size;
 reg captured;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin held<=0;captured<=0;saved_epoch<=0;saved_size<=0;mem_ready<=0;bus_error<=0;read_data<=0;end
  else begin
   if(!(selected && mem_valid))begin held<=0;mem_ready<=0;bus_error<=0;end
   if(selected && mem_valid && !held)begin
    held<=1;mem_ready<=1;bus_error<=0;read_data<=0;
    if(address[1:0]!=0 || write_strobes!=0)bus_error<=1;
    else case(address)
     8'h00:begin
      saved_epoch<=epoch;saved_size<=size_bytes;captured<=1;
      read_data<={28'b0,configured,duplicate,present,resolved};
     end
     8'h04:if(captured)read_data<=saved_epoch;else bus_error<=1;
     8'h08:if(captured)read_data<=saved_size[31:0];else bus_error<=1;
     8'h0c:if(captured)read_data<={16'b0,saved_size[47:32]};else bus_error<=1;
     8'h10:read_data<=1;
     default:bus_error<=1;
    endcase
   end
  end
 end
endmodule
