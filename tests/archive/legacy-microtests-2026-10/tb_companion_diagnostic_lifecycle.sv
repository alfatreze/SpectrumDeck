`timescale 1ns/1ps
module tb_companion_diagnostic_lifecycle;
 reg clk=0;always #5 clk=~clk;
 reg cold=0,request_run=0,idle=1;
 wire cpu_run,admit,cancel,quiescent;
 companion_diagnostic_lifecycle dut(clk,cold,request_run,idle,cpu_run,admit,cancel,quiescent,clk,cold);
 initial begin
  repeat(4)@(negedge clk);cold=1;repeat(20)@(negedge clk);
  if(cpu_run || !quiescent)$fatal(1,"cold wait");
  request_run=1;repeat(20)repeat(20)@(negedge clk);if(!cpu_run || !admit)$fatal(1,"Reset Exit");
  idle=0;request_run=0;repeat(20)@(negedge clk);
  if(!cpu_run || !cancel || admit)$fatal(1,"occupied reset erased CPU lifetime");
  // New Exit cannot revoke cancellation or reuse an occupied command.
  request_run=1;repeat(20)@(negedge clk);
  if(!cpu_run || !cancel || admit)$fatal(1,"early Exit revoked drain");
  idle=1;@(negedge clk);if(cpu_run || admit)$fatal(1,"drain must precede restart");
  repeat(20)@(negedge clk);if(!cpu_run || !admit)$fatal(1,"drained restart");
  request_run=0;repeat(20)@(negedge clk);if(cpu_run || !quiescent)$fatal(1,"idle Reset Enter");
  cold=0;@(negedge clk);if(cpu_run || admit || cancel)$fatal(1,"cold assertion");
  $display("PASS lifecycle: startup waits Exit, occupied Enter cancels/admission blocked/CPU survives until drain, early Exit waits drain, clean restart/idle/cold reset");$finish;
 end
endmodule
