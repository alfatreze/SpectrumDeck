// SPDX-License-Identifier: MIT
// Diagnostic signal-level frontend, not a production MMIO allocation.
// All ports are supervisor-domain. Submit is captured once on ready/valid;
// producer drops submit after acceptance. cancel/ack are pulse requests.
// Command grant, acceptance and drain must come from companion_transport_control.
// Reset only jointly with drained bridge lifetime; cancellation uses this API.
module companion_supervisor_adapter #(parameter [31:0] BUFFER_BASE=0)(
 input wire clk,reset_n,
 input wire submit_valid,output wire submit_ready,
 input wire [15:0] submit_slot,input wire [47:0] submit_offset,input wire [8:0] submit_bytes,
 output wire offer,output reg [197:0] packet,
 input wire grant,rejected,transport_busy,accepted,input wire [31:0] accepted_ticket,
 output reg in_flight,submit_failed,output wire idle,
 input wire result_valid,input wire [31:0] result_ticket,input wire [8:0] result_bytes,input wire [2:0] result_error,
 output wire status_valid,output wire [31:0] status_ticket,output wire [8:0] status_bytes,output wire [2:0] status_error,
 input wire cancel,input wire ack_valid,input wire [31:0] ack_ticket,
 output reg result_take,release_valid,output reg [31:0] release_ticket,input wire release_received,
 input wire read_valid,output wire read_ready,input wire [31:0] read_ticket,input wire [8:0] read_offset,
 output wire read_response_valid,input wire read_response_take,output wire [7:0] read_data,output wire read_error,
 output wire [5:0] ram_word_addr,input wire [31:0] ram_word_data
);
 reg pending,granted_seen,accepted_seen,ack_pending,release_sent,submitted;
 reg [31:0] ticket;
 wire configured=BUFFER_BASE!=0 && BUFFER_BASE[1:0]==0 && BUFFER_BASE<=32'hffffff00;
 assign idle=!in_flight && !pending && !transport_busy && !release_valid;
 assign submit_ready=idle && !submitted;
 assign offer=pending;
 assign status_valid=in_flight && accepted_seen && result_valid && result_ticket==ticket && !ack_pending && !cancel;
 assign status_ticket=status_valid?result_ticket:32'b0;
 assign status_bytes=status_valid?result_bytes:9'b0;
 assign status_error=status_valid?result_error:3'b0;
 wire [7:0] reader_data;wire reader_error;
 assign read_error=reader_error || ack_pending || cancel || !in_flight;
 assign read_data=read_error?8'b0:reader_data;
 wire own_accept=in_flight && granted_seen && accepted;
 companion_payload_reader reader(clk,reset_n,own_accept,accepted_ticket,result_valid,result_ticket,result_bytes,result_error,
  result_take,release_valid,release_ticket,read_valid,read_ready,read_ticket,read_offset,
  read_response_valid,read_response_take,reader_data,reader_error,ram_word_addr,ram_word_data);
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin pending<=0;granted_seen<=0;accepted_seen<=0;ack_pending<=0;release_sent<=0;submitted<=0;ticket<=0;
   in_flight<=0;submit_failed<=0;packet<=0;result_take<=0;release_valid<=0;release_ticket<=0;end
  else begin
   result_take<=0;
   if(!submit_valid)submitted<=0;
   if(submit_valid && submit_ready)begin
    submitted<=1;submit_failed<=0;
    if(configured && submit_bytes!=0 && submit_bytes<=256)begin
     packet<={submit_slot,submit_offset[31:0],submit_offset[47:32],BUFFER_BASE,{23'b0,submit_bytes},6'b010000,64'b0};
     pending<=1;in_flight<=1;granted_seen<=0;accepted_seen<=0;ack_pending<=0;release_sent<=0;
    end else submit_failed<=1;
   end
   if(pending && grant)begin pending<=0;granted_seen<=1;end
   if(pending && rejected)begin pending<=0;in_flight<=0;submit_failed<=1;end
   if(own_accept)begin accepted_seen<=1;ticket<=accepted_ticket;end
   if(in_flight && (cancel || (ack_valid && accepted_seen && ack_ticket==ticket)))ack_pending<=1;
   if(in_flight && accepted_seen && ack_pending)begin
    // Consume late result even after cancel, without exposing its payload.
    if(result_valid && result_ticket==ticket)result_take<=1;
    if(!release_sent)begin release_valid<=1;release_ticket<=ticket;release_sent<=1;end
   end
   if(release_valid && release_received)release_valid<=0;
   if(in_flight && accepted_seen && ack_pending && release_sent && !release_valid && !release_received &&
      !transport_busy && !result_valid && !pending)begin in_flight<=0;accepted_seen<=0;end
  end
 end
endmodule
