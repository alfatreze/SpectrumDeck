// SPDX-License-Identifier: MIT
// Supervisor-domain guarded byte access to the transport's registered RAM port.
// Bind accepted/ticket to supervisor broker receipt, not a requested command.
// Hold coherent result until copying finishes. Take or matching ticketed release
// revokes reads until the next accepted epoch, including early cancellation.
// Cancellation drains transport through its own API; it does not reset RAM.
// This is a request/response interface, not an allocated production MMIO bank.
module companion_payload_reader(
 input wire clk,reset_n,
 input wire accepted,input wire [31:0] accepted_ticket,
 input wire result_valid,input wire [31:0] result_ticket,
 input wire [8:0] result_bytes,input wire [2:0] result_error,
 input wire result_take,release_valid,input wire [31:0] release_ticket,
 input wire request_valid,output wire request_ready,
 input wire [31:0] request_ticket,input wire [8:0] request_offset,
 output reg response_valid,input wire response_take,
 output wire [7:0] response_data,output wire response_error,
 output reg [5:0] ram_word_addr,input wire [31:0] ram_word_data
);
 localparam IDLE=0,WAIT_RAM=1,CAPTURE=2;
 reg [1:0] state;reg submitted,failed,revoked;reg [31:0] active_ticket;
 reg [31:0] ticket;reg [8:0] offset,count;reg [7:0] data;
 wire releasing=release_valid && release_ticket==(accepted?accepted_ticket:active_ticket);
 wire live=!accepted && !revoked && result_ticket==active_ticket && result_valid && result_error==0 && result_bytes!=0 && result_bytes<=256 && !result_take && !releasing;
 wire authorized=live && result_ticket==ticket && result_bytes==count && offset<count;
 wire request_ok=live && request_ticket==result_ticket && request_offset<result_bytes;
 assign request_ready=state==IDLE && !response_valid && !submitted;
 // Revocation cannot expose a previously captured byte while response is held.
 assign response_error=failed || !authorized;
 assign response_data=response_valid && !response_error?data:8'b0;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin state<=IDLE;submitted<=0;failed<=1;revoked<=1;active_ticket<=0;ticket<=0;offset<=0;count<=0;
   data<=0;response_valid<=0;ram_word_addr<=0;end
  else begin
   if(accepted)begin active_ticket<=accepted_ticket;revoked<=0;end
   if(result_take || releasing)revoked<=1;
   if(!request_valid)submitted<=0;
   if(response_valid && response_take)response_valid<=0;
   case(state)
    IDLE:if(request_valid && request_ready)begin
     submitted<=1;ticket<=request_ticket;offset<=request_offset;count<=result_bytes;data<=0;
     failed<=!request_ok;
     if(request_ok)begin ram_word_addr<=request_offset[7:2];state<=WAIT_RAM;end
     else response_valid<=1;
    end
    // RAM samples the new address at this edge. Capture only on the next edge.
    WAIT_RAM:state<=CAPTURE;
    CAPTURE:begin
     failed<=!authorized;data<=authorized?(ram_word_data >> (offset[1:0]*8)):8'b0;
     response_valid<=1;state<=IDLE;
    end
    default:begin state<=IDLE;failed<=1;data<=0;response_valid<=1;end
   endcase
  end
 end
endmodule
