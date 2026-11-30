`timescale 1ns/1ps
module tb_companion_catalog_bus;
 reg clk=0,rst=1,valid=0,ready=1;always #5 clk=~clk;
 reg [7:0] address=0;reg [31:0] wd=0;reg [3:0] ws=0;
 wire mr,error,publish;wire [31:0] rd;wire [95:0] status;wire [1519:0] titles;integer publishes=0;
 companion_catalog_bus dut(clk,rst,1'b1,valid,address,wd,ws,mr,rd,error,32'h10000000,1'b1,ready,publish,status,titles);
 always @(posedge clk)if(rst && publish)publishes<=publishes+1;
 task access(input [7:0] at,input [31:0] data,input [3:0] strobes,input reject);
  begin
   @(negedge clk);address=at;wd=data;ws=strobes;valid=1;@(posedge clk);#1;
   if(!mr || error!==reject)$fatal(1,"catalog bus access %h",at);
   repeat(3)@(posedge clk);@(negedge clk);valid=0;@(posedge clk);#1;
  end
 endtask
 initial begin
  #1;rst=0;#11;rst=1;
  access(24,0,0,0);if(rd!=2)$fatal(1,"ABI");
  access(0,3,15,0);access(4,32'h12345678,15,0);access(8,32'h01050100,15,0);
  access(12,1,15,1);if(publishes)$fatal(1,"incomplete title published");
  access(32,32'h41414100,15,1);access(220,32'h41414141,15,1);
  for(integer n=0;n<47;n++)access(32+n*4,32'h41414141,15,0);
  access(12,1,15,1);if(publishes)$fatal(1,"missing last word published");
  access(220,32'h0000e941,15,0);access(20,2,15,0);access(12,1,15,0);
  if(publishes!=1 || titles[1519:1504]!==16'he941)$fatal(1,"title word lanes/held once");
  access(12,1,15,1);if(publishes!=1)$fatal(1,"old coverage reused");
  ready=0;for(integer n=0;n<48;n++)access(32+n*4,n==47?32'h00004242:32'h42424242,15,0);
  if(titles[7:0]!==8'h41)$fatal(1,"staging mutated admitted packet");
  access(12,1,15,1);ready=1;access(20,2,15,0);access(12,1,15,0);
  if(publishes!=2 || titles!=={190{8'h42}})$fatal(1,"second packet");
  access(0,6,15,0);access(12,1,15,1); // Nonready cannot publish live rows.
  access(8,0,15,0);access(12,1,15,0);if(publishes!=3)$fatal(1,"cancel empty snapshot");
  rst=0;#1;if(status!==0 || titles!=={190{8'h20}})$fatal(1,"reset packet");
  @(negedge clk);rst=1;access(0,3,15,0);access(8,32'h00010000,15,0);access(12,1,15,1);
  if(publishes!=3)$fatal(1,"reset reused word coverage");
  $display("PASS catalog bus: ABI2/full48word coverage/lane-padding/printable/busy/held-once/immutable packet/reset coverage/nonready row exclusion");$finish;
 end
 initial begin #30000;$fatal(1,"timeout");end
endmodule
