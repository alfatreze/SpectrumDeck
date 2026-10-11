`timescale 1ns/1ps
module tb_enable_cadence;
 reg clk=0;always #5 clk=~clk;
 reg [4:0] turbo=31;
 reg cpu_en=1,tape_active=0;
 reg [63:0] status=0;
 wire tape_ce,wd_ce,u765_ce;wire [4:0] selected;
 enables_under_test dut(clk,turbo,cpu_en,tape_active,status,tape_ce,wd_ce,u765_ce,selected);
 integer phase,oldmask,newmask,enable_pair,cycle=0,requests=0;
 reg previous_ce=0;
 function automatic [4:0] mask(input integer n);
  case(n)0:mask=1;1:mask=3;2:mask=7;3:mask=15;default:mask=31;endcase
 endfunction
 task automatic check;
  begin
   @(posedge clk);#1;cycle=cycle+1;
   if(cycle>1 && previous_ce && u765_ce)$fatal(1,"Adjacent enables");
   if({tape_ce,wd_ce}!=={2{u765_ce}})$fatal(1,"Peripheral cadence mismatch");
   previous_ce=u765_ce;if(u765_ce)requests=requests+1;
  end
 endtask
 initial begin
  // The named block wraps the actual production statements. Align every
  // stimulus pair to each possible previous counter phase.
  check();
  for(phase=0;phase<64;phase=phase+1)
   for(oldmask=0;oldmask<5;oldmask=oldmask+1)
    for(newmask=0;newmask<5;newmask=newmask+1)
     for(enable_pair=0;enable_pair<4;enable_pair=enable_pair+1)begin
      @(negedge clk);dut.enable_generator.counter=phase;turbo=mask(oldmask);cpu_en=enable_pair[0];
      check();@(negedge clk);turbo=mask(newmask);cpu_en=enable_pair[1];check();
     end
  // Exercise the actual combinational speed selector, including automatic
  // tape turbo and every persisted speed value.
  for(phase=0;phase<32;phase=phase+1)begin
   @(negedge clk);status[24:22]=phase[2:0];status[6]=phase[3];tape_active=phase[4];#1;
   if(!selected[0])$fatal(1,"Turbo selector produced odd-edge enable mask");
  end
  $display("PASS production enable cadence: 6400 adjacent input combinations, 32 selector combinations, %0d edges, %0d enabled samples",cycle,requests);$finish;
 end
endmodule
