`timescale 1ns/1ps
// Observation fixture only. DDIO models ideal polarity; no DRAM data model.
module altddio_out #(parameter extend_oe_disable="OFF", intended_device_family="Cyclone V",
 invert_output="OFF", lpm_hint="UNUSED", lpm_type="altddio_out", oe_reg="UNREGISTERED",
 power_up_high="OFF", width=1)
 (input datain_h,datain_l,outclock,aclr,aset,oe,outclocken,sclr,sset,output dataout);
 assign dataout=outclock ? datain_h : datain_l;
endmodule
module tb_sdram_command_timing;
 reg clk=0,init=1,rd=0,we=0;
 reg [24:0] addr=0;
 wire [15:0] dq;
 wire [12:0] a;
 wire [1:0] ba;
 wire cs,ras,cas,wren,cke,memclk,ready,ml,mh;
 wire [7:0] dout;
 always #(1000.0/112/2) clk=~clk;
 sdram dut(.init(init),.clk(clk),.SDRAM_DQ(dq),.SDRAM_A(a),.SDRAM_BA(ba),
 .SDRAM_nCS(cs),.SDRAM_nRAS(ras),.SDRAM_nCAS(cas),.SDRAM_nWE(wren),
 .SDRAM_CKE(cke),.SDRAM_CLK(memclk),.SDRAM_DQML(ml),.SDRAM_DQMH(mh),
 .addr(addr),.dout(dout),.din(8'h55),.we(we),.rd(rd),.ready(ready));
 integer edge_no=0;
 always @(posedge memclk) begin
  edge_no=edge_no+1;
  if ({ras,cas,wren}!=3'b111)
   $display("CMD %0d %0t %03b %04h",edge_no,$time,{ras,cas,wren},a);
 end
 initial begin
  repeat(4) @(negedge clk);
  init=0;
  $display("RELEASE %0d",edge_no);
  repeat(12300) @(negedge clk);
  rd=1;
  repeat(30) @(negedge clk);
  rd=0;
  repeat(30) @(negedge clk);
  addr=25'h2000;we=1;
  repeat(2000) @(negedge clk);
  $display("PASS command observation");
  $finish;
 end
endmodule
