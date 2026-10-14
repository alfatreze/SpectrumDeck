// SPDX-License-Identifier: MIT
// Cold-only lifetime: 65536 bridge edges (~883us at nominal 74.25MHz).
// Register power-up values and bridge-clock availability require device validation.
// PLL fault is terminal until reconfiguration. PLLs are held in reset, but
// transport reset releases stay high: a clock fault is not proof of host drain.
module companion_diagnostic_startup(
 input wire bridge_clk,supervisor_locked,pixel_locked,
 output reg cold_ready=0,startup_complete=0,clock_fault=0,
 output wire pll_reset
);
 reg [15:0] cold_count=0;
 (* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED", preserve *)
 reg [2:0] supervisor_lock_sync=0,pixel_lock_sync=0;
 reg [3:0] stable_count=0;
 assign pll_reset=!cold_ready || clock_fault;
 always @(posedge bridge_clk)begin
  if(!cold_ready)begin
   cold_count<=cold_count+1'b1;
   if(&cold_count)cold_ready<=1;
  end
  // Establish explicit runtime state throughout the cold hold, rather than
  // relying only on power-up values for the lock/reset feedback loop.
  if(!cold_ready)begin
   supervisor_lock_sync<=0;pixel_lock_sync<=0;stable_count<=0;
   startup_complete<=0;clock_fault<=0;
  end else begin
   supervisor_lock_sync<={supervisor_lock_sync[1:0],supervisor_locked};
   pixel_lock_sync<={pixel_lock_sync[1:0],pixel_locked};
   if(!startup_complete)begin
    if(supervisor_lock_sync[2] && pixel_lock_sync[2])begin
     stable_count<=stable_count+1'b1;
     if(&stable_count)startup_complete<=1;
    end else stable_count<=0;
   end else if(!supervisor_lock_sync[2] || !pixel_lock_sync[2])clock_fault<=1;
  end
 end
endmodule
