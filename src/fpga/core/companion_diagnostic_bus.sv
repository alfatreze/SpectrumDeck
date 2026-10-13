// SPDX-License-Identifier: MIT
// Relative-register diagnostic bus. Parent supplies selected after explicit
// target decode; no absolute MMIO address or production bank is allocated here.
// One request per valid assertion; hold valid/address/data/strobes until ready,
// then deassert valid before next request. All ports share supervisor clk.
module companion_diagnostic_bus(
 input wire clk,reset_n,selected,mem_valid,input wire [7:0] address,
 input wire [31:0] write_data,input wire [3:0] write_strobes,
 output reg mem_ready,output reg [31:0] read_data,output reg bus_error,
 output reg submit_valid,input wire submit_ready,
 output reg [15:0] submit_slot,output reg [47:0] submit_offset,output reg [8:0] submit_bytes,
 input wire idle,in_flight,submit_failed,status_valid,input wire [31:0] status_ticket,
 input wire [8:0] status_bytes,input wire [2:0] status_error,
 output reg cancel,ack_valid,output wire [31:0] ack_ticket,
 output reg copy_valid,input wire copy_ready,output wire [31:0] copy_ticket,output reg [8:0] copy_offset,
 input wire copy_response_valid,output reg copy_response_take,input wire [7:0] copy_data,input wire copy_error,
 input wire clock_configured,input wire [31:0] milliseconds
);
 reg held,copy_wait,fault;reg [31:0] ticket;
 assign ack_ticket=ticket;assign copy_ticket=ticket;
 wire request=selected && mem_valid;
 wire writing=|write_strobes;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin held<=0;copy_wait<=0;fault<=0;mem_ready<=0;read_data<=0;bus_error<=0;submit_valid<=0;
   submit_slot<=0;submit_offset<=0;submit_bytes<=0;ticket<=0;cancel<=0;ack_valid<=0;
   copy_valid<=0;copy_offset<=0;copy_response_take<=0;end
  else begin
   submit_valid<=0;cancel<=0;ack_valid<=0;copy_response_take<=0;
   if(!request)begin held<=0;mem_ready<=0;bus_error<=0;end
   // Request must stay asserted through completion. Parent cannot cancel a
   // pending CPU read by dropping valid; transport cancel is the control API.
   if(copy_wait && copy_response_valid)begin
    copy_wait<=0;copy_valid<=0;copy_response_take<=1;
    read_data<={23'b0,copy_error,(copy_error?8'b0:copy_data)};bus_error<=copy_error;if(copy_error)fault<=1;mem_ready<=1;
   end
   if(request && !held && !copy_wait)begin
    held<=1;mem_ready<=1;read_data<=0;bus_error<=0;
    if(address[1:0]!=0 || (writing && write_strobes!=4'b1111))begin bus_error<=1;fault<=1;end
    else if(writing)begin
     case(address)
      8'h00:if(idle && write_data<=65535)submit_slot<=write_data[15:0];else begin bus_error<=1;fault<=1;end
      8'h04:if(idle)submit_offset[31:0]<=write_data;else begin bus_error<=1;fault<=1;end
      8'h08:if(idle && write_data<=65535)submit_offset[47:32]<=write_data[15:0];else begin bus_error<=1;fault<=1;end
      8'h0c:if(idle && write_data>=1 && write_data<=256)submit_bytes<=write_data[8:0];else begin bus_error<=1;fault<=1;end
      8'h10:case(write_data)
       1:if(submit_ready && submit_bytes!=0 && clock_configured)submit_valid<=1;else begin bus_error<=1;fault<=1;end
       2:if(status_valid && ticket==status_ticket)ack_valid<=1;else begin bus_error<=1;fault<=1;end
       4:if(in_flight)cancel<=1;else begin bus_error<=1;fault<=1;end
       8:fault<=0;
       default:begin bus_error<=1;fault<=1;end
      endcase
      8'h20:ticket<=write_data;
      8'h24:if(write_data<=511)copy_offset<=write_data[8:0];else begin bus_error<=1;fault<=1;end
      default:begin bus_error<=1;fault<=1;end
     endcase
    end else begin
     case(address)
      8'h14:read_data<={25'b0,fault,clock_configured,submit_failed,in_flight,status_valid,submit_ready,idle};
      8'h18:read_data<=status_valid?status_ticket:0;
      8'h1c:read_data<=status_valid?{13'b0,status_error,7'b0,status_bytes}:0;
      8'h28:if(copy_ready)begin copy_valid<=1;copy_wait<=1;mem_ready<=0;end else begin bus_error<=1;fault<=1;end
      8'h2c:if(clock_configured)read_data<=milliseconds;else begin bus_error<=1;fault<=1;end
      8'h30:read_data<=1; // Version of this relative-register diagnostic ABI.
      default:begin bus_error<=1;fault<=1;end
     endcase
    end
   end
  end
 end
endmodule
