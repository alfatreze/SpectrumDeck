// SPDX-License-Identifier: MIT
// Diagnostic read-only response selection for the actual APF register port.
// core_bridge_cmd updates its read register on the request edge; endian
// conversion is combinational. Capture selection on that same edge and hold
// until the next read, including while address changes during SPI prefetch.
// No extra data pipeline or endian conversion. Logical bus, not a SPI PHY.
module companion_diagnostic_bridge_mux(
 input wire clk,reset_n,input wire [31:0] address,input wire rd,wr,
 input wire [31:0] apf_data,
 output wire apf_rd,apf_wr,output wire [31:0] read_data
);
 function automatic known_read(input [31:0] a);
  begin
   known_read=0;
   if(a[1:0]==0)begin
    if(a[31:8]==24'hf80000)case(a[7:0])
     0,4,8,8'h40,8'h44,8'h48,8'h4c:known_read=1;
    endcase
    if(a[31:8]==24'hf80010)case(a[7:0])
     0,4,8,8'h20,8'h24,8'h28,8'h2c:known_read=1;
    endcase
    if(a>=32'hf8002000 && a<=32'hf80020fc)known_read=1;
    if(a>=32'hf8002380 && a<=32'hf8002388)known_read=1;
   end
  end
 endfunction
 function automatic known_write(input [31:0] a);
  begin
   known_write=0;
   if(a[1:0]==0)begin
    if(a[31:8]==24'hf80000)case(a[7:0])
     0,8'h20,8'h24,8'h28,8'h2c:known_write=1;
    endcase
    if(a[31:8]==24'hf80010)case(a[7:0])
     0,4,8,8'h40,8'h44,8'h48,8'h4c:known_write=1;
    endcase
    if(a>=32'hf8002000 && a<=32'hf80020fc)known_write=1;
   end
  end
 endfunction
 reg selected;
 assign apf_rd=rd && known_read(address);
 assign apf_wr=wr && known_write(address);
 assign read_data=selected?apf_data:32'b0;
 always @(posedge clk or negedge reset_n)
  if(!reset_n)selected<=0;else if(rd)selected<=known_read(address);
endmodule
