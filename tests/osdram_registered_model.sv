// SPDX-License-Identifier: MIT
// Functional model of generated port geometry and registered address/output.
// No collision, analogue, initialization-file, or vendor timing qualification.
module osdram(input [11:0] address_a,input [14:0] address_b,
 input clock_a,clock_b,input [7:0] data_a,input wren_a,wren_b,
 output reg [7:0] q_a,output reg q_b);
 reg [7:0] memory[0:4095]; reg [11:0] addr_a;reg [14:0] addr_b;
 initial begin addr_a=0;addr_b=0;q_a=0;q_b=0;
  for(integer i=0;i<4096;i=i+1)memory[i]=(i*37+13)&255;
 end
 always @(posedge clock_a)begin
  addr_a<=address_a;q_a<=memory[addr_a];
  if(wren_a)memory[address_a]<=data_a;
 end
 always @(posedge clock_b)begin
  addr_b<=address_b;q_b<=memory[addr_b[14:3]][addr_b[2:0]];
  if(wren_b)$fatal(1,"Video port must remain read-only");
 end
endmodule
