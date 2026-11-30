`timescale 1ns/1ps
module tb_companion_lifecycle_pulse;
 reg bridge=0,clk=0;always #2 bridge=~bridge;always #17 clk=~clk;
 reg cold=0,request_run=0,idle=1;wire cpu_run,admit,cancel,quiescent;
`ifdef LEVEL_REFERENCE
 companion_diagnostic_lifecycle dut(clk,cold,request_run,idle,cpu_run,admit,cancel,quiescent);
`else
 companion_diagnostic_lifecycle dut(clk,cold,request_run,idle,cpu_run,admit,cancel,quiescent,bridge,cold);
`endif
 initial begin
  repeat(5)@(negedge clk);cold=1;@(negedge bridge);request_run=1;
  repeat(25)@(negedge clk);if(!cpu_run || !admit)$fatal(1,"Run delivery");idle=0;
  // Entire Enter/Exit pulse occurs strictly between two supervisor edges.
  @(posedge clk);#1;@(negedge bridge);request_run=0;@(negedge bridge);request_run=1;
  repeat(25)@(negedge clk);if(!cpu_run || !cancel || admit)$fatal(1,"short Reset Enter lost");
  idle=1;@(negedge clk);if(cpu_run)$fatal(1,"drain before restart");
  repeat(30)@(negedge clk);if(!cpu_run || !admit)$fatal(1,"queued Exit lost");
  $display("PASS source-clock short Enter survives early Exit and ordered drain/restart across unequal clocks");$finish;
 end
endmodule
