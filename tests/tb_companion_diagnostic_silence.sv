`timescale 1ns/1ps
module tb_companion_diagnostic_silence;
 reg clk=0;always #5 clk=~clk;reg reset_n=0;
 wire lrck,data;companion_diagnostic_silence dut(clk,reset_n,lrck,data);
 integer n;
 initial begin
  repeat(4)@(negedge clk);if(lrck!==0 || data!==0)$fatal(1,"silent reset");
  reset_n=1;
  for(n=1;n<=1024;n=n+1)begin @(negedge clk);if(lrck!==((n/128)%2) || data!==0)$fatal(1,"silent I2S divide");end
  reset_n=0;@(negedge clk);if(lrck!==0 || data!==0)$fatal(1,"silent assertion");
  $display("PASS silent I2S:4complete256-master-cycle frames/all-zero data/reset");$finish;
 end
endmodule
