// SPDX-License-Identifier: MIT
// Supervisor-domain preparation broker, not wired to core_top. A producer holds
// offer/packet until its grant pulse. Legacy busy excludes companion reservation.
// command_received must be the real mailbox receipt; target_done must be its
// new-epoch qualified supervisor flag. drained means real command AND payload,
// result/release lifetimes drained, not simply target_done or firmware timeout.
// reserved_ticket is available before strobe and must cross coherently with
// the command in the future tagged acceptance interface (not a raw CDC wire).
// Reset only on a proven globally drained transport lifetime; tickets saturate.
module companion_command_broker #(parameter [31:0] BUFFER_BASE=32'h00000000)(
 input wire clk,reset_n,
 input wire legacy_offer,legacy_busy,input wire [197:0] legacy_packet,
 input wire companion_offer,input wire [197:0] companion_packet,
 output reg legacy_grant,companion_grant,companion_rejected,
 output wire command_strobe,output reg [197:0] command_packet,
 input wire command_received,target_done,drained,
 output reg busy,companion_owner,accepted,
 output reg [31:0] accepted_ticket,output wire ticket_exhausted,output reg [31:0] reserved_ticket
);
 localparam IDLE=0,PREPARE=1,SEND=2,ACTIVE=3,DRAIN=4;
 reg [2:0] state;reg [31:0] ticket_counter;
 wire [31:0] length=companion_packet[101:70];
 wire descriptor_ok=BUFFER_BASE!=0 && BUFFER_BASE[1:0]==0 && BUFFER_BASE<=32'hffffff00 &&
  companion_packet[133:102]==BUFFER_BASE && companion_packet[69:64]==6'b010000 && length!=0 && length<=256;
 assign command_strobe=state==SEND;
 assign ticket_exhausted=ticket_counter==32'hffffffff;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin
   state<=IDLE;busy<=0;companion_owner<=0;accepted<=0;accepted_ticket<=0;
   legacy_grant<=0;companion_grant<=0;companion_rejected<=0;command_packet<=0;ticket_counter<=0;reserved_ticket<=0;
  end else begin
   legacy_grant<=0;companion_grant<=0;companion_rejected<=0;accepted<=0;
   case(state)
    IDLE:begin
     if(legacy_offer)begin command_packet<=legacy_packet;legacy_grant<=1;
      busy<=1;companion_owner<=0;reserved_ticket<=0;state<=PREPARE;end
     else if(companion_offer && !legacy_busy)begin
      if(!descriptor_ok || ticket_exhausted)companion_rejected<=1;
      else begin command_packet<=companion_packet;companion_grant<=1;
       busy<=1;companion_owner<=1;reserved_ticket<=ticket_counter+1'b1;state<=PREPARE;end
     end
    end
    // Force strobe low until previous receipt has actually deasserted.
    PREPARE:if(!command_received)state<=SEND;
    SEND:if(command_received)begin
     accepted<=1;state<=ACTIVE;
     if(companion_owner)begin ticket_counter<=ticket_counter+1'b1;accepted_ticket<=ticket_counter+1'b1;end
    end
    ACTIVE:if(target_done)state<=DRAIN;
    DRAIN:if(drained && !command_received)begin state<=IDLE;busy<=0;companion_owner<=0;end
    default:state<=DRAIN;
   endcase
  end
 end
`ifdef FORMAL
`include "companion_broker_formal.svh"
`endif
endmodule
