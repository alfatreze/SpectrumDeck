`timescale 1ns/1ps
module tb_companion_diagnostic_display;
 reg pixel_clk=0,cpu_clk=0,reset_n=1,valid=0;
 always #5 pixel_clk=~pixel_clk;
 always #7 cpu_clk=~cpu_clk;
 reg [95:0] status=0;
 wire ready,configured,de,hs,vs,skip;wire [23:0] rgb;wire [95:0] visible;
 companion_diagnostic_display #(.PIXEL_HZ(12288000),.FONT_FILE("font.hex")) dut(
  .supervisor_clk(cpu_clk),.supervisor_reset_n(reset_n),.pixel_clk(pixel_clk),.pixel_reset_n(reset_n),
  .publish_valid(valid),.publish_ready(ready),.publish_status(status),.visible_status(visible),
  .configured(configured),.video_rgb(rgb),.video_de(de),.video_hs(hs),.video_vs(vs),.video_skip(skip));
 wire [23:0] disabled_rgb;wire disabled_de,disabled_hs,disabled_vs;
 companion_diagnostic_display #(.PIXEL_HZ(12288000)) disabled(
  .supervisor_clk(cpu_clk),.supervisor_reset_n(reset_n),.pixel_clk(pixel_clk),.pixel_reset_n(reset_n),
  .publish_valid(1'b0),.publish_status(96'd0),.video_rgb(disabled_rgb),
  .video_de(disabled_de),.video_hs(disabled_hs),.video_vs(disabled_vs));
 integer frame=-1,h,v,i,file_handle;
 reg expected_de;reg [95:0] expected_status;
 task publish(input [95:0] value);
  begin
   @(negedge cpu_clk);while(!ready)@(negedge cpu_clk);
   status=value;valid=1;
   @(posedge cpu_clk);@(negedge cpu_clk);valid=0;
   // Mutating the source afterward must not mutate the in-flight snapshot.
   status=96'hffffffffffffffffffffffff;
  end
 endtask
 initial begin
  #1;reset_n=0;#11;reset_n=1;
  wait(frame==0 && de);publish(96'h000000010041123456780003);
  wait(frame==1 && de);publish(96'h00000001010089abcdef0705);
 end
 initial begin
  file_handle=$fopen("pixels.hex","w");
  wait(reset_n==0);wait(reset_n==1);
  @(negedge pixel_clk);#1;
  while(!vs)begin @(negedge pixel_clk);#1;end
  h=0;v=0;
  for(i=0;i<614400;i=i+1)begin
   if(vs)frame=frame+1;
   case(frame)
    0:expected_status=0;
    1:expected_status=96'h000000010041123456780003;
    2:expected_status=96'h00000001010089abcdef0705;
    default:$fatal(1,"frame index");
   endcase
   if(visible!==expected_status)$fatal(1,"status changed within frame %0d h=%0d v=%0d",frame,h,v);
   expected_de=h>=16 && h<336 && v>=16 && v<256;
   if(de!==expected_de || hs!==(h==4) || vs!==(h==0 && v==0) || skip!==0)
    $fatal(1,"display control alignment %0d %0d",h,v);
   if(!de && rgb!==0)$fatal(1,"blank RGB leak");
   if(disabled_rgb!==0 || disabled_de!==0 || disabled_hs!==0 || disabled_vs!==0)$fatal(1,"missing font output");
   if(de)$fwrite(file_handle,"%06h\n",rgb);
   if(h==399)begin h=0;v=(v+1)%512;end else h=h+1;
   if(i<614399)begin @(negedge pixel_clk);#1;end
  end
  $fclose(file_handle);
  reset_n=0;#1;if({rgb,de,hs,vs}!==0 || visible!==0)$fatal(1,"reset output");
  $display("PASS diagnostic display: three coherent frames, asynchronous publication, registered glyph/control alignment and reset");
  $finish;
 end
 initial begin #7000000;$fatal(1,"timeout");end
endmodule
