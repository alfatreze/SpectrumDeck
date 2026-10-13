// SPDX-License-Identifier: MIT
// Coherent supervisor-domain timebase. CLOCK_HZ must be the reviewed actual
// supervisor clock frequency, integral kHz. Default0 disables the clock.
// Reset is the transport lifetime reset, not a local timeout/cancel operation.
module companion_millisecond_clock #(parameter integer CLOCK_HZ=0)(
 input wire clk,reset_n,output wire configured,output reg [31:0] milliseconds
);
 localparam integer DIVISOR=CLOCK_HZ/1000;
 localparam integer BITS=DIVISOR>1?$clog2(DIVISOR):1;
 reg [BITS-1:0] cycles;
 assign configured=CLOCK_HZ>=1000 && CLOCK_HZ%1000==0;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin cycles<=0;milliseconds<=0;end
  else if(configured)begin
   if(cycles==DIVISOR-1)begin cycles<=0;milliseconds<=milliseconds+1'b1;end
   else cycles<=cycles+1'b1;
  end
 end
endmodule
