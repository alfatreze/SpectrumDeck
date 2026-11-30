// SPDX-License-Identifier: MIT
// Isolated integration component, not wired into production core_top.
// One legacy producer holds write_strobe/descriptor until command_received.
// lifetime_busy MUST include pending native requests, byte consumption and CPU
// completion ACK, including gaps between APF commands. Status polls are not
// offers: the APF status mailbox pushes changes without a request toggle.
// All ports are supervisor-domain. Global accepted/result inputs are qualified
// by this adapter's own grant; legacy result ticket is zero. No local cancel or
// timeout can release a legacy operation. Joint drained reset contract applies.
module companion_legacy_command_adapter(
 input wire clk,reset_n,
 input wire write_strobe,input wire [197:0] command,input wire lifetime_busy,
 output wire legacy_busy,legacy_offer,output reg [197:0] legacy_packet,
 input wire legacy_grant,transport_accepted,transport_busy,
 output reg command_received,target_ack,target_done,output reg [2:0] target_error,
 input wire result_valid,input wire [31:0] result_ticket,input wire [2:0] result_error,
 output reg result_take,release_valid,input wire release_received,
 output wire [31:0] release_ticket,output reg active
);
 reg submitted,pending,granted,accepted_seen,result_seen,release_sent;
 assign legacy_busy=lifetime_busy || active;
 assign legacy_offer=pending;
 assign release_ticket=32'b0;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin
   submitted<=0;pending<=0;granted<=0;accepted_seen<=0;result_seen<=0;release_sent<=0;
   legacy_packet<=0;command_received<=0;target_ack<=0;target_done<=0;target_error<=0;
   result_take<=0;release_valid<=0;active<=0;
  end else begin
   result_take<=0;
   if(!write_strobe)begin submitted<=0;command_received<=0;end
   if(write_strobe && !submitted && !active)begin
    submitted<=1;pending<=1;active<=1;legacy_packet<=command;
    granted<=0;accepted_seen<=0;result_seen<=0;release_sent<=0;
    command_received<=0;target_ack<=0;target_done<=0;target_error<=0;
   end
   if(pending && legacy_grant)begin pending<=0;granted<=1;end
   if(active && granted && transport_accepted && !accepted_seen)begin
    accepted_seen<=1;command_received<=1;
   end
   // A stale completion cannot pass before this command's acceptance.
   if(active && accepted_seen && result_valid && result_ticket==0 && !result_seen)begin
    target_ack<=1;target_done<=1;target_error<=result_error;result_seen<=1;result_take<=1;
    release_valid<=1;release_sent<=1;
   end
   if(release_valid && release_received)release_valid<=0;
   if(active && result_seen && release_sent && !release_valid && !release_received &&
      !transport_busy && !result_valid && !pending)begin
    active<=0;granted<=0;accepted_seen<=0;
   end
  end
 end
endmodule
