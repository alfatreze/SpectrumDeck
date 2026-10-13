`timescale 1ns/1ps
module tb_companion_presentation_bus;
 reg clk=0,rst=1,selected=1,valid=0,configured=1,ready=1;
 always #5 clk=~clk;
 reg [7:0] address=0;reg [31:0] wd=0;reg [3:0] ws=0;
 wire mr,error,publish;wire [31:0] rd;wire [95:0] status;
 integer publishes=0;
 companion_presentation_bus dut(clk,rst,selected,valid,address,wd,ws,mr,rd,error,
  32'h30000033,configured,ready,publish,status);
 always @(posedge clk)if(rst && publish)publishes<=publishes+1;
 task access(input [7:0] at,input [31:0] data,input [3:0] strobes,input reject,input [31:0] expected);
  begin
   @(negedge clk);address=at;wd=data;ws=strobes;valid=1;
   @(posedge clk);#1;if(!mr || error!==reject || (!strobes && rd!==expected))$fatal(1,"bus access %h %h",at,rd);
   repeat(3)begin @(posedge clk);#1;if(!mr)$fatal(1,"held ready");end
   @(negedge clk);valid=0;@(posedge clk);#1;
  end
 endtask
 initial begin
  #1;rst=0;#11;rst=1;
  access(24,0,0,0,1);access(16,0,0,0,32'h30000033);
  access(0,3,15,0,0);access(4,32'h12345678,15,0,0);access(8,32'h02050100,15,0,0);
  access(12,1,15,0,0);
  if(publishes!=1 || status!==96'h000002050100123456780003)$fatal(1,"held publish duplicated");
  ready=0;access(12,1,15,1,0);access(20,0,0,0,6);
  access(20,2,15,0,0);access(20,0,0,0,4);
  access(0,7,15,1,0);access(0,32'h10000,15,1,0);
  access(8,32'h00060100,15,1,0);access(8,32'h01000100,15,1,0);access(8,32'h05050100,15,1,0);
  access(0,0,1,1,0);access(1,0,0,1,0);access(28,0,0,1,0);
  if(publishes!=1)$fatal(1,"rejected publish effect");
  configured=0;ready=1;access(12,1,15,1,0);
  configured=1;access(20,2,15,0,0);access(12,1,15,0,0);
  if(publishes!=2 || status!==96'h000002050100123456780003)$fatal(1,"invalid staging changed publication");
  selected=0;@(negedge clk);valid=1;repeat(4)begin @(posedge clk);#1;if(mr)$fatal(1,"unselected decode");end
  valid=0;rst=0;#1;if(mr || publish || status!==0)$fatal(1,"reset");
  $display("PASS presentation bus: staging/bounds/decode/alignment/partial/configured/busy/fault-clear/held-once/snapshot/reset");$finish;
 end
 initial begin #20000;$fatal(1,"timeout");end
endmodule
