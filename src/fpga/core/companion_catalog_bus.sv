// SPDX-License-Identifier: MIT
// Isolated relative register bank; caller supplies decode. All bus signals and
// sampled_key share supervisor clk. No production address allocation.
// v2 title snapshot: every one of48 title words must be staged before each
// nonempty READY publication; last word has two valid bytes and zero padding.
module companion_catalog_bus(
 input wire clk,reset_n,selected,mem_valid,input wire [7:0] address,
 input wire [31:0] write_data,input wire [3:0] write_strobes,
 output reg mem_ready,output reg [31:0] read_data,output reg bus_error,
 input wire [31:0] sampled_key,input wire display_configured,publish_ready,
 output reg publish_valid,output reg [95:0] publish_status,output reg [1519:0] publish_titles
);
 reg held,fault;reg [15:0] state_error;reg [31:0] ticket,geometry;
 reg [1519:0] titles;reg [47:0] title_written;
 function automatic printable(input [7:0] value);
  printable=(value>=32 && value<=126)||value>=160;
 endfunction
 wire request=selected && mem_valid;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin held<=0;fault<=0;mem_ready<=0;read_data<=0;bus_error<=0;
   state_error<=0;ticket<=0;geometry<=0;publish_valid<=0;publish_status<=0;
   titles<={190{8'h20}};publish_titles<={190{8'h20}};title_written<=0;end
  else begin
   publish_valid<=0;
   if(!request)begin held<=0;mem_ready<=0;bus_error<=0;end
   if(request && !held)begin
    held<=1;mem_ready<=1;read_data<=0;bus_error<=0;
    if(address[1:0]!=0 || (|write_strobes && write_strobes!=15))begin bus_error<=1;fault<=1;end
    else if(|write_strobes && address>=8'h20 && address<=8'hdc)begin
     if(printable(write_data[7:0]) && printable(write_data[15:8]) &&
        (address==8'hdc ? write_data[31:16]==0 : printable(write_data[23:16]) && printable(write_data[31:24])))begin
      if(address==8'hdc)titles[1519:1504]<=write_data[15:0];
      else titles[((address-8'h20)>>2)*32+:32]<=write_data;
      title_written[(address-8'h20)>>2]<=1;
     end else begin bus_error<=1;fault<=1;end
    end
    else if(|write_strobes)case(address)
     0:if(write_data<=65535 && write_data[7:0]<=6)state_error<=write_data[15:0];else begin bus_error<=1;fault<=1;end
     4:ticket<=write_data;
     8:if(write_data[23:16]<=5 && (write_data[23:16]==0 ? write_data[31:24]==0 : write_data[31:24]<write_data[23:16]))geometry<=write_data;else begin bus_error<=1;fault<=1;end
     12:if(write_data==1 && display_configured && publish_ready && !publish_valid &&
           (state_error[7:0]==3 ? geometry[23:16]==0 || (&title_written) : geometry[23:16]==0))begin
      publish_status<={16'd0,geometry[31:24],geometry[23:16],geometry[15:0],ticket,state_error};
      publish_titles<=titles;title_written<=0;publish_valid<=1;
     end else begin bus_error<=1;fault<=1;end
     20:if(write_data==2)fault<=0;else begin bus_error<=1;fault<=1;end
     default:begin bus_error<=1;fault<=1;end
    endcase
    else case(address)
     16:read_data<=sampled_key;
     20:read_data<={29'd0,display_configured,fault,publish_ready && !publish_valid};
     24:read_data<=2;
     default:begin bus_error<=1;fault<=1;end
    endcase
   end
  end
 end
endmodule
