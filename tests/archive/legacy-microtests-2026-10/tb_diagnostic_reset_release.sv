`timescale 1ns/1ps
module tb_diagnostic_reset_release;
 reg cpu_clk=0,pixel_clk=0,raw_reset_n=0,cpu_run=1,pixel_run=1;
 always #71 if(cpu_run)cpu_clk=~cpu_clk;
 always #41 if(pixel_run)pixel_clk=~pixel_clk;
 wire cpu_reset_n,pixel_reset_n;
 reset_release cpu(cpu_clk,raw_reset_n,cpu_reset_n),pixel(pixel_clk,raw_reset_n,pixel_reset_n);
 integer cpu_edges=0,pixel_edges=0,checks=0,phase;
 always @(negedge raw_reset_n)begin cpu_edges=0;pixel_edges=0;end
 always @(posedge cpu_clk)begin
  if(raw_reset_n)cpu_edges=cpu_edges+1;else cpu_edges=0;
  #0.001;
  if(cpu_reset_n !== (raw_reset_n && cpu_edges>=3))$fatal(1,"CPU reset release edge count %0d",cpu_edges);
  checks=checks+1;
 end
 always @(posedge pixel_clk)begin
  if(raw_reset_n)pixel_edges=pixel_edges+1;else pixel_edges=0;
  #0.001;
  if(pixel_reset_n !== (raw_reset_n && pixel_edges>=3))$fatal(1,"pixel reset release edge count %0d",pixel_edges);
  checks=checks+1;
 end
 task assert_joint;
 begin raw_reset_n=0;#0.002;if(cpu_reset_n!==0 || pixel_reset_n!==0)$fatal(1,"asynchronous reset assertion delayed");end endtask
 initial begin
  #1;raw_reset_n=1;#3;assert_joint();
  for(phase=0;phase<32;phase=phase+1)begin
   #(phase*3+5);raw_reset_n=1;
   wait(cpu_reset_n && pixel_reset_n);#13;assert_joint();
  end
  // Even an extended raw deassertion cannot release a stopped local domain.
  @(negedge cpu_clk);cpu_run=0;raw_reset_n=1;
  #900;if(cpu_reset_n || !pixel_reset_n)$fatal(1,"stopped CPU reset released");
  cpu_run=1;wait(cpu_reset_n);assert_joint();
  @(negedge pixel_clk);pixel_run=0;raw_reset_n=1;
  #900;if(pixel_reset_n || !cpu_reset_n)$fatal(1,"stopped pixel reset released");
  pixel_run=1;wait(pixel_reset_n);assert_joint();
  $display("PASS reset release:32jointphase cases/2stopped domains, asynchronous assertion and exactly3local edges; checks=%0d",checks);$finish;
 end
 initial begin #100000;$fatal(1,"reset fixture timeout");end
endmodule
