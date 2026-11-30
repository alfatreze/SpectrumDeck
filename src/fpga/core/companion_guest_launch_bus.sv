// SPDX-License-Identifier: MIT
// Explicitly selected diagnostic control bank; no absolute production address.
// Control 0: prepare1/cancel2/evidence4/commit8/fail16. Token4, evidence8,
// status12 (preparing/run/rejected/exhausted/fault), ABI16. Full words only.
module companion_guest_launch_bus(
 input wire clk,reset_n,guest_clk,selected,valid,input wire [7:0] address,
 input wire [31:0] data,input wire [3:0] strobes,
 output reg ready,output reg [31:0] read_data,output reg error,
 input wire transport_idle,hard_failure,output wire run_permission,guest_reset_n,output reg fault
);
 reg handled,prepare,cancel,failed,evidence_valid,commit;
 reg [31:0] token;reg [2:0] evidence;
 wire [31:0] epoch;wire preparing,rejected,exhausted;
 companion_guest_launch_control control(clk,reset_n,guest_clk,prepare,cancel,failed || hard_failure,transport_idle,
  evidence_valid,token,evidence,commit,token,epoch,preparing,run_permission,rejected,exhausted,guest_reset_n);
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin handled<=0;ready<=0;read_data<=0;error<=0;fault<=0;token<=0;evidence<=0;
   prepare<=0;cancel<=0;failed<=0;evidence_valid<=0;commit<=0;end
  else begin
   prepare<=0;cancel<=0;failed<=0;evidence_valid<=0;commit<=0;
   if(rejected)fault<=1;
   if(!valid || !selected)begin handled<=0;ready<=0;error<=0;end
   else if(!handled)begin
    handled<=1;ready<=1;read_data<=0;error<=0;
    if(address[1:0] || (strobes!=0 && strobes!=15))begin error<=1;fault<=1;end
    else if(strobes==0)case(address)
     0:read_data<=0;
     4:read_data<=epoch;
     8:read_data<={29'b0,evidence};
     12:read_data<={27'b0,fault,exhausted,rejected,run_permission,preparing};
     16:read_data<=1;
     default:begin error<=1;fault<=1;end
    endcase
    else case(address)
     0:case(data)
      1:prepare<=1;2:cancel<=1;4:evidence_valid<=1;8:commit<=1;16:failed<=1;
      default:begin error<=1;fault<=1;end
     endcase
     4:token<=data;
     8:if(data<=7)evidence<=data[2:0];else begin error<=1;fault<=1;end
     12:if(data==1)fault<=0;else begin error<=1;fault<=1;end
     default:begin error<=1;fault<=1;end
    endcase
   end
  end
 end
endmodule
