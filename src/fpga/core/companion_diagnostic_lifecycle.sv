// SPDX-License-Identifier: MIT
// Ordered acknowledged APF Run/Stop crossing. A short source-domain Reset
// Enter remains queued even if Exit follows before a supervisor edge. Stop
// is consumed only after CPU stopped/full ownership drain; then queued Run
// can arrive. Caller supplies one joint lifetime reset, released locally.
module companion_diagnostic_lifecycle(
 input wire clk,lifetime_reset_n,request_run,front_idle,
 output reg cpu_run,output wire admit,cancel,output wire quiescent,
 input wire bridge_clk,bridge_reset_n
);
 reg previous_run,sent_run,stop_queued;
 wire send=stop_queued || request_run!=sent_run;
 wire message_run=stop_queued?1'b0:request_run;
 wire ready,valid,run;
 wire consume=front_idle && !cpu_run;
 cdc_mailbox #(.WIDTH(1)) commands(bridge_clk,bridge_reset_n,send,ready,message_run,
  clk,lifetime_reset_n,valid,consume,run);
 always @(posedge bridge_clk or negedge bridge_reset_n)begin
  if(!bridge_reset_n)begin previous_run<=0;sent_run<=0;stop_queued<=0;end
  else begin
   previous_run<=request_run;
   if(send && ready)begin sent_run<=message_run;if(!message_run)stop_queued<=0;end
   // Capture every falling level at its source. If this edge already sent
   // Stop, it is represented; otherwise preserve it through mailbox busy.
   if(previous_run && !request_run && !(send && ready && !message_run))stop_queued<=1;
  end
 end
 assign cancel=valid && !run;
 assign admit=cpu_run && !cancel;
 assign quiescent=!cpu_run && front_idle;
 always @(posedge clk or negedge lifetime_reset_n)begin
  if(!lifetime_reset_n)cpu_run<=0;
  else if(valid)begin
   if(run)begin if(consume)cpu_run<=1;end
   else if(front_idle)cpu_run<=0;
  end
 end
endmodule
