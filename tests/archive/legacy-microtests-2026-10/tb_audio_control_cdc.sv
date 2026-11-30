`timescale 1ns/1ps
module tb_audio_control_cdc;
 reg src=0,dst=0,run_src=1,run_dst=1,rstn=0;
 always #7 if(run_src) src=~src;
 always #11 if(run_dst) dst=~dst;
 reg [6:0] word=0;
 wire [6:0] observed;
 wire valid,local_n;
 audio_control_cdc dut(src,dst,rstn,word,observed,valid,local_n);
 reg [6:0] accepted=0;
 integer deliveries=0, submissions=0, i;
 always @(posedge src) if(dut.control_reset_n && dut.changed && dut.ready) begin
   accepted=word; submissions=submissions+1;
 end
 always @(posedge dst) if(local_n && dut.valid) begin
   if(dut.received !== accepted) $fatal(1,"Torn or stale control word");
   deliveries=deliveries+1;
 end
 task await_word(input [6:0] wanted);
 integer n;
 begin : wait_loop
   for(n=0;n<200;n=n+1) begin
    @(negedge dst);
    if(valid && observed===wanted) disable wait_loop;
   end
   $fatal(1,"Latest control did not arrive: %h wanted %h",observed,wanted);
 end
 endtask
 initial begin
  #1; rstn=0; #35; rstn=1;
  for(i=0;i<128;i=i+1) begin @(negedge src);word=i;await_word(i);end
  // Stop destination while source changes faster than the mailbox can drain.
  @(negedge dst);run_dst=0;
  for(i=0;i<80;i=i+1) begin @(negedge src);word=(i*17)%128;end
  @(negedge src);word=7'h6d;
  #17;run_dst=1;await_word(7'h6d);
  // Joint assertion must clear publication without either clock running.
  @(negedge src);run_src=0;@(negedge dst);run_dst=0;
  #3;rstn=0;#1;
  if(valid!==0 || observed!==0 || local_n!==0) $fatal(1,"Stopped-clock reset failed");
  word=7'h53;#19;rstn=1;#31;
  if(local_n!==0 || valid!==0) $fatal(1,"Released without local clocks");
  run_src=1;run_dst=1;await_word(7'h53);
  // Reset a transfer in flight and require the post-reset setting.
  @(negedge src);word=7'h1a;repeat(2)@(negedge src);
  rstn=0;#23;word=7'h75;rstn=1;await_word(7'h75);
  repeat(80)@(negedge dst);
  $display("PASS audio control all128/coalescing/stopped clocks/reset; submissions=%0d deliveries=%0d",submissions,deliveries);
  $finish;
 end
 initial begin #300000; $fatal(1,"timeout");end
endmodule
