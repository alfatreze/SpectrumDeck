// SPDX-License-Identifier: MIT
// Isolated native-service binding. Parent supplies two explicit selected banks:
// native_selected uses EXISTING native IOCTL offsets; owner_selected is a
// separate diagnostic-only reservation ABI (control0/status4/version8/fault12).
// No absolute production allocation. Only service-required native reads exist.
// Joint drained reset only. No timeout/reset/automatic ownership revocation.
module companion_native_ioctl_bus(
 input wire clk,reset_n,native_selected,owner_selected,cpu_valid,
 input wire [7:0] address,input wire [31:0] write_data,input wire [3:0] strobes,
 output reg ready,output reg [31:0] read_data,output reg error,
 input wire loader_idle,loader_download,loader_complete,input wire [2:0] loader_error,
 input wire transport_busy,frontend_idle,frontend_offer,
 output reg reserved,fault,output reg download_request,complete_ack,
 output reg [31:0] requested_size,requested_low,output reg [15:0] requested_high,requested_slot,
 output reg [7:0] requested_index
);
 reg handled;
 wire claim_ready=!reserved && loader_idle && !transport_busy && frontend_idle && !frontend_offer;
 wire release_ready=reserved && loader_idle && !transport_busy;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin
   ready<=0;read_data<=0;error<=0;handled<=0;reserved<=0;fault<=0;
   download_request<=0;complete_ack<=0;requested_size<=0;requested_low<=0;
   requested_high<=0;requested_slot<=0;requested_index<=0;
  end else if(!cpu_valid || !(native_selected || owner_selected))begin
   ready<=0;error<=0;handled<=0;
  end else if(!handled)begin
   ready<=1;handled<=1;error<=0;read_data<=0;
   if((native_selected && owner_selected) || address[1:0]!=0 || (strobes!=0 && strobes!=15))begin error<=1;fault<=1;end
   else if(owner_selected)begin
    if(strobes==0)begin
     case(address)
      0:read_data<=0;
      4:read_data<={28'b0,fault,release_ready,reserved,claim_ready};
      8:read_data<=1;
      12:read_data<={31'b0,fault};
      default:begin error<=1;fault<=1;end
     endcase
    end else begin
     case(address)
      0:if(write_data==1 && claim_ready)reserved<=1;
        else if(write_data==2 && release_ready)reserved<=0;
        else begin error<=1;fault<=1;end
      12:if(write_data==1)fault<=0;else begin error<=1;fault<=1;end
      default:begin error<=1;fault<=1;end
     endcase
    end
   end else if(strobes==0)begin
    case(address)
     8'h10:read_data<={31'b0,loader_download};
     8'h20:read_data<={31'b0,loader_complete};
     8'h24:read_data<={29'b0,loader_error};
     default:begin error<=1;fault<=1;end
    endcase
   end else if(!reserved)begin error<=1;fault<=1;end
   else begin
    case(address)
     8'h00:requested_size<=write_data;
     8'h04:if(write_data[31:16]==0)requested_high<=write_data[15:0];else begin error<=1;fault<=1;end
     8'h08:requested_low<=write_data;
     8'h0c:if(write_data[31:16]==0)requested_slot<=write_data[15:0];else begin error<=1;fault<=1;end
     8'h10:if(write_data<=1)download_request<=write_data[0];else begin error<=1;fault<=1;end
     8'h20:if(write_data<=1)complete_ack<=write_data[0];else begin error<=1;fault<=1;end
     8'h24:if(write_data[31:8]==0)requested_index<=write_data[7:0];else begin error<=1;fault<=1;end
     default:begin error<=1;fault<=1;end
    endcase
   end
  end
 end
endmodule
