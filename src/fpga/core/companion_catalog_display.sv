// SPDX-License-Identifier: MIT
// Isolated five-row diagnostic catalog. Full 256x12 Tamzen glyph initializer.
// One coherent title/status snapshot is consumed per frame. Resource/physical
// qualification is required for the deliberately bounded register bundle.
// Both resets assert jointly; release on each domain's own clock.
module companion_catalog_display #(
 parameter integer PIXEL_HZ=0, parameter FONT_FILE=""
)(
 input wire supervisor_clk,supervisor_reset_n,pixel_clk,pixel_reset_n,
 input wire publish_valid,output wire publish_ready,
 // v1: reserved16/selection8/row_count8/bytes16/ticket32/error8/state8.
 input wire [95:0] publish_status,
 input wire [1519:0] publish_titles,
 output reg [95:0] visible_status,
 output reg [1519:0] visible_titles,
 output wire configured,
 output reg [23:0] video_rgb,
 output reg video_de,video_hs,video_vs,
 output wire video_skip
);
 wire active,frame_start;wire [8:0] x;wire [7:0] y;
 wire [23:0] raster_rgb;wire raster_de,raster_hs,raster_vs,raster_configured;
 companion_diagnostic_raster #(.PIXEL_HZ(PIXEL_HZ)) raster(
  .pixel_clk(pixel_clk),.reset_n(pixel_reset_n),.pixel_rgb({7'd0,x,y}),
  .configured(raster_configured),.render_active(active),.frame_start(frame_start),.x(x),.y(y),
  .video_rgb(raster_rgb),.video_de(raster_de),.video_hs(raster_hs),.video_vs(raster_vs),.video_skip(video_skip));
 wire status_valid;wire [1615:0] pending_snapshot;
 cdc_mailbox #(.WIDTH(1616)) status_mailbox(
  .src_clk(supervisor_clk),.src_reset_n(supervisor_reset_n),
  .src_valid(publish_valid),.src_ready(publish_ready),.src_data({publish_titles,publish_status}),
  .dst_clk(pixel_clk),.dst_reset_n(pixel_reset_n),.dst_valid(status_valid),
  .dst_ready(frame_start),.dst_data(pending_snapshot));
 always @(posedge pixel_clk or negedge pixel_reset_n)begin
  if(!pixel_reset_n)begin visible_status<=0;visible_titles<={190{8'h20}};end
  else if(status_valid && frame_start)begin
   visible_status<=pending_snapshot[95:0];visible_titles<=pending_snapshot[1615:96];
  end
 end

 assign configured=raster_configured && FONT_FILE!="";
 reg [7:0] font [0:3071];
 initial if(FONT_FILE!="")$readmemh(FONT_FILE,font);
 function automatic [7:0] letter(input [255:0] text,input integer length,column);
  if(column>=0 && column<length)letter=text[(length-1-column)*8+:8];else letter=8'h20;
 endfunction
 function automatic [7:0] hex_digit(input [3:0] n);
  hex_digit=n<10 ? 8'd48+n : 8'd65+n-10;
 endfunction
 function automatic [7:0] character(input integer row,column,input [95:0] status);
  begin
   character=8'h20;
   case(row)
    0:character=letter("SPECTRUMDECK DIAGNOSTIC",23,column);
    2:case(status[7:0])
     0:character=letter("IDLE",4,column);
     1:character=letter("LOADING CATALOG",15,column);
     2:character=letter("READING PAGE",12,column);
     3:character=letter("READY",5,column);
     4:character=letter("DRAINING TRANSFER",17,column);
     5:character=letter("ERROR - RETRY AVAILABLE",23,column);
     6:character=letter("CANCELED",8,column);
     default:character=letter("INVALID STATUS",14,column);
    endcase
    10:begin
     if(column<6)character=letter("ERROR ",6,column);
     else if(column<8)character=hex_digit(status[15:8] >> ((7-column)*4));
     else if(column>=9 && column<15)character=letter("BYTES ",6,column-9);
     else if(column>=15 && column<19)character=hex_digit(status[63:48] >> ((18-column)*4));
    end
    11:begin
     if(column<7)character=letter("TICKET ",7,column);
     else if(column<15)character=hex_digit(status[47:16] >> ((14-column)*4));
    end
    12:character=letter("A: LOAD / RETRY",15,column);
    13:character=letter("B: CANCEL",9,column);
   endcase
  end
 endfunction
 // Raster outputs encode the current coordinate. This registered ROM read
 // and its metadata receive exactly the same pixel, then stage together.
 wire [8:0] px=raster_rgb[16:8];wire [7:0] py=raster_rgb[7:0];
 wire text_area=raster_de && px>=8 && px<312 && py>=16;
 wire [8:0] tx=px-9'd8;wire [7:0] ty=py-8'd16;
 wire title_line=text_area && visible_status[7:0]==3 && visible_status[71:64]<=5 &&
                 visible_status[79:72]<visible_status[71:64] && (ty>>4)>=4 &&
                 (ty>>4)<4+visible_status[71:64];
 wire [7:0] code=title_line ? visible_titles[(((ty>>4)-4)*38+(tx>>3))*8+:8] : character(ty>>4,tx>>3,visible_status);
 wire glyph_area=text_area && ty[3:0]>=2 && ty[3:0]<14;
 wire [11:0] font_address=code*12+(ty[3:0]-2);
 reg [7:0] glyph_row;reg [2:0] glyph_column;
 reg lit_area,staged_de,staged_hs,staged_vs,selected_line;
 always @(posedge pixel_clk or negedge pixel_reset_n)begin
  if(!pixel_reset_n)begin glyph_row<=0;glyph_column<=0;lit_area<=0;staged_de<=0;staged_hs<=0;staged_vs<=0;selected_line<=0;end
  else begin
   glyph_row<=configured && glyph_area ? font[font_address] : 8'd0;
   glyph_column<=tx[2:0];lit_area<=glyph_area;
   selected_line<=title_line && ((ty>>4)-4)==visible_status[79:72];
   staged_de<=configured && raster_de;staged_hs<=configured && raster_hs;staged_vs<=configured && raster_vs;
  end
 end
 always @(negedge pixel_clk or negedge pixel_reset_n)begin
  if(!pixel_reset_n)begin video_rgb<=0;video_de<=0;video_hs<=0;video_vs<=0;end
  else begin
   video_rgb<=staged_de ? (lit_area && glyph_row[glyph_column] ? 24'he6edf3 : selected_line ? 24'h25435b : 24'h101820) : 24'd0;
   video_de<=staged_de;video_hs<=staged_hs;video_vs<=staged_vs;
  end
 end
endmodule
