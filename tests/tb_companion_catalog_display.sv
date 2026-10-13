`timescale 1ns/1ps
module tb_companion_catalog_display;
 reg pixel_clk=0,cpu_clk=0,reset_n=1,valid=0;
 always #5 pixel_clk=~pixel_clk;always #7 cpu_clk=~cpu_clk;
 reg [95:0] status=0;reg [1519:0] titles={190{8'h20}};
 wire ready,configured,de,hs,vs,skip;wire [23:0] rgb;wire [95:0] visible;wire [1519:0] visible_titles;
 reg [1519:0] page_a,page_b;
 reg [7:0] title_bytes[0:379];
 initial begin $readmemh("titles.hex",title_bytes);end
 companion_catalog_display #(.PIXEL_HZ(12288000),.FONT_FILE("font.hex")) dut(
  .supervisor_clk(cpu_clk),.supervisor_reset_n(reset_n),.pixel_clk(pixel_clk),.pixel_reset_n(reset_n),
  .publish_valid(valid),.publish_ready(ready),.publish_status(status),.publish_titles(titles),
  .visible_status(visible),.visible_titles(visible_titles),.configured(configured),
  .video_rgb(rgb),.video_de(de),.video_hs(hs),.video_vs(vs),.video_skip(skip));
 integer frame=-1,h,v,i,file_handle;reg [95:0] expected;reg [1519:0] expected_titles;
 task publish(input [95:0] value,input [1519:0] text);
  begin
   @(negedge cpu_clk);while(!ready)@(negedge cpu_clk);status=value;titles=text;valid=1;
   @(posedge cpu_clk);@(negedge cpu_clk);valid=0;status=0;titles=0;
  end
 endtask
 initial begin
  #1;reset_n=0;#11;reset_n=1;
  for(integer n=0;n<190;n++)begin page_a[n*8+:8]=title_bytes[n];page_b[n*8+:8]=title_bytes[n+190];end
  wait(frame==0 && de);publish(96'h000001050041123456780003,page_a);
  wait(frame==1 && de);publish(96'h00000001010089abcdef0003,page_b);
 end
 initial begin
  file_handle=$fopen("pixels.hex","w");wait(!reset_n);wait(reset_n);
  @(negedge pixel_clk);#1;while(!vs)begin @(negedge pixel_clk);#1;end
  h=0;v=0;
  for(i=0;i<614400;i=i+1)begin
   if(vs)frame=frame+1;
   case(frame)
    0:begin expected=0;expected_titles={190{8'h20}};end
    1:begin expected=96'h000001050041123456780003;expected_titles=page_a;end
    2:begin expected=96'h00000001010089abcdef0003;expected_titles=page_b;end
    default:$fatal(1,"frame index");
   endcase
   if(visible!==expected || visible_titles!==expected_titles)$fatal(1,"title snapshot tore within frame");
   if(de!==(h>=16 && h<336 && v>=16 && v<256) || hs!==(h==4) || vs!==(h==0 && v==0) || skip!==0)$fatal(1,"catalog display alignment");
   if(!de && rgb!==0)$fatal(1,"blank RGB leak");
   if(de)$fwrite(file_handle,"%06h\n",rgb);
   if(h==399)begin h=0;v=(v+1)%512;end else h=h+1;
   if(i<614399)begin @(negedge pixel_clk);#1;end
  end
  $fclose(file_handle);reset_n=0;#1;
  if({rgb,de,hs,vs}!==0 || visible!==0 || visible_titles!=={190{8'h20}})$fatal(1,"joint reset");
  $display("PASS catalog display: three whole frames, Latin1/five rows/selection/page shrink/held immutable snapshot/reset");$finish;
 end
 initial begin #7000000;$fatal(1,"timeout");end
endmodule
