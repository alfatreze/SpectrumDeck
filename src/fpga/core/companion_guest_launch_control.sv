// SPDX-License-Identifier: MIT
// Startup/destructive-stop interlock, not snapshot restoration or live pause.
// Control inputs are supervisor-domain pulses; evidence belongs to a prepared
// epoch and is validated by the adapter/firmware, NOT inferred from catalog OK.
// transport_idle must include actual command/buffer/native reservation drain.
// Guest-only cancellation never resets supervisor/APF or shared transport.
module companion_guest_launch_control(
 input wire supervisor_clk,reset_n,guest_clk,
 input wire prepare,cancel,failed,transport_idle,
 input wire evidence_valid,input wire [31:0] evidence_epoch,input wire [2:0] evidence,
 input wire commit,input wire [31:0] commit_epoch,
 output reg [31:0] epoch,output reg preparing,run_permission,rejected,
 output wire exhausted,guest_reset_n
);
 reg [2:0] verified;
 assign exhausted=epoch==32'hffffffff;
 reset_release guest_release(guest_clk,reset_n && run_permission,guest_reset_n);
 always @(posedge supervisor_clk or negedge reset_n)begin
  if(!reset_n)begin epoch<=0;preparing<=0;run_permission<=0;verified<=0;rejected<=0;end
  else begin
   rejected<=0;
   if(cancel || failed)begin preparing<=0;run_permission<=0;verified<=0;end
   else if(prepare)begin
    if(!preparing && !run_permission && transport_idle && !exhausted)begin
     epoch<=epoch+1'b1;preparing<=1;verified<=0;
    end else rejected<=1;
   end else begin
    if(evidence_valid)begin
     if(preparing && evidence_epoch==epoch)verified<=evidence;
     else rejected<=1;
    end
    if(commit)begin
     if(preparing && commit_epoch==epoch && verified==3'b111 && transport_idle)begin
      preparing<=0;run_permission<=1;
     end else rejected<=1;
    end
   end
  end
 end
`ifdef FORMAL
`include "companion_guest_launch_control_formal.svh"
`endif
endmodule
