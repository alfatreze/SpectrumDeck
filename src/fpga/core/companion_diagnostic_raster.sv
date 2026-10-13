// SPDX-License-Identifier: MIT
// Isolated 320x240 APF diagnostic raster. The caller supplies a reviewed
// 12.288MHz pixel clock and its 90-degree APF clock; this module makes neither.
// No guest timing dependency. RGB must be combinational for the exposed x/y.
// Output RGB and controls are captured together on the falling pixel edge.
module companion_diagnostic_raster #(parameter integer PIXEL_HZ=0)(
 input wire pixel_clk, reset_n,
 input wire [23:0] pixel_rgb,
 output wire configured,
 output wire render_active, frame_start,
 output wire [8:0] x,
 output wire [7:0] y,
 output reg [23:0] video_rgb,
 output reg video_de, video_hs, video_vs,
 output wire video_skip
);
 reg [8:0] horizontal, vertical;
 reg running;
 assign configured=PIXEL_HZ==12288000;
 assign render_active=reset_n && configured && running &&
                      horizontal>=16 && horizontal<336 &&
                      vertical>=16 && vertical<256;
 assign x=render_active ? horizontal-9'd16 : 9'd0;
 assign y=render_active ? vertical-9'd16 : 8'd0;
 assign frame_start=reset_n && configured && running && horizontal==0 && vertical==0;
 assign video_skip=1'b0;
 always @(posedge pixel_clk or negedge reset_n)begin
  if(!reset_n)begin horizontal<=0;vertical<=0;running<=0;end
  else if(configured)begin
   running<=1;
   if(running)begin
    if(horizontal==399)begin horizontal<=0;vertical<=vertical+1'b1;end
    else horizontal<=horizontal+1'b1;
   end
  end
 end
 always @(negedge pixel_clk or negedge reset_n)begin
  if(!reset_n)begin video_rgb<=0;video_de<=0;video_hs<=0;video_vs<=0;end
  else begin
   video_rgb<=render_active ? pixel_rgb : 24'd0;
   video_de<=render_active;
   video_hs<=configured && running && horizontal==4;
   video_vs<=frame_start;
  end
 end
endmodule
