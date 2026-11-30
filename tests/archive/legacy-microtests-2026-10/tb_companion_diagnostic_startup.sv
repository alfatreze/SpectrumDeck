`timescale 1ns/1ps
module tb_companion_diagnostic_startup;
 reg clk=0;always #7 clk=~clk;
 reg supervisor_lock=0,pixel_lock=0;
 wire cold,started,fault,pll_reset;
 wire cold2,started2,fault2,pll_reset2;
 reg supervisor_lock2=0,pixel_lock2=0;
 companion_diagnostic_startup dut(clk,supervisor_lock,pixel_lock,cold,started,fault,pll_reset);
 companion_diagnostic_startup other(clk,supervisor_lock2,pixel_lock2,cold2,started2,fault2,pll_reset2);
 integer n;
 initial begin
  for(n=1;n<65536;n=n+1)begin
   @(negedge clk);
   if(cold || started || !pll_reset)$fatal(1,"cold hold too short");
  end
  @(negedge clk);
  if(!cold || started || pll_reset)$fatal(1,"cold release edge");
  // Brief lock and independent lock disagreement must not start execution.
  supervisor_lock=1;pixel_lock=1;repeat(9)@(negedge clk);
  pixel_lock=0;repeat(8)@(negedge clk);
  if(started || fault)$fatal(1,"transient initial lock admitted");
  pixel_lock=1;repeat(18)@(negedge clk);
  if(started)$fatal(1,"sustained lock qualified early");
  repeat(4)@(negedge clk);if(!started || fault)$fatal(1,"sustained lock not admitted");
  supervisor_lock2=1;pixel_lock2=1;repeat(24)@(negedge clk);
  if(!started2)$fatal(1,"second lifetime not started");
  supervisor_lock=0;pixel_lock2=0;repeat(6)@(negedge clk);
  if(!fault || !fault2 || !pll_reset || !pll_reset2 || !started || !started2)$fatal(1,"terminal fault not retained");
  supervisor_lock=1;pixel_lock2=1;repeat(40)@(negedge clk);
  if(!fault || !fault2 || !pll_reset || !pll_reset2 || !started || !started2)$fatal(1,"automatic fault recovery");
  $display("PASS startup: exact65536 cold edges, transient/disagreeing/stable lock, independent terminal supervisor/pixel faults, no local reset/recovery");$finish;
 end
 initial begin #1100000;$fatal(1,"startup timeout");end
endmodule
