`timescale 1ns/1ps
module tb_companion_diagnostic_raster;
 reg clk=0,reset_n=1,clock_running=1;
 always #5 if(clock_running)clk=~clk;
 wire configured,active,start,de,hs,vs,skip;
 wire [8:0] x;wire [7:0] y;wire [23:0] rgb;
 wire [23:0] pattern={7'd0,x, y};
 companion_diagnostic_raster #(.PIXEL_HZ(12288000)) dut(
  .pixel_clk(clk),.reset_n(reset_n),.pixel_rgb(pattern),.configured(configured),
  .render_active(active),.frame_start(start),.x(x),.y(y),
  .video_rgb(rgb),.video_de(de),.video_hs(hs),.video_vs(vs),.video_skip(skip));
 wire [23:0] disabled_rgb,bad_rgb;wire disabled_de,bad_de,disabled_hs,bad_hs,disabled_vs,bad_vs;
 companion_diagnostic_raster disabled(.pixel_clk(clk),.reset_n(reset_n),.pixel_rgb(24'hffffff),
  .video_rgb(disabled_rgb),.video_de(disabled_de),.video_hs(disabled_hs),.video_vs(disabled_vs));
 companion_diagnostic_raster #(.PIXEL_HZ(7000000)) bad(.pixel_clk(clk),.reset_n(reset_n),.pixel_rgb(24'hffffff),
  .video_rgb(bad_rgb),.video_de(bad_de),.video_hs(bad_hs),.video_vs(bad_vs));
 integer h,v,i,frames=0,pixels=0,lines=0,vs_age;
 reg expected_de;reg [23:0] expected_rgb,saved;
 task check_cycles(input integer count);
  begin
   h=0;v=0;vs_age=999;
   for(i=0;i<count;i=i+1)begin
    @(negedge clk);#1;
    if(vs)vs_age=0;else vs_age=vs_age+1;
    if(hs && vs_age<3)$fatal(1,"HS too close to VS");
    expected_de=h>=16 && h<336 && v>=16 && v<256;
    expected_rgb=expected_de ? (((h-16)<<8)|(v-16)) : 0;
    if(de!==expected_de || hs!==(h==4) || vs!==(h==0 && v==0) || rgb!==expected_rgb || skip!==0)
     $fatal(1,"raster mismatch h=%0d v=%0d rgb=%h",h,v,rgb);
    if(disabled_rgb!==0 || disabled_de!==0 || disabled_hs!==0 || disabled_vs!==0 ||
       bad_rgb!==0 || bad_de!==0 || bad_hs!==0 || bad_vs!==0)$fatal(1,"unconfigured output");
    if(de)pixels=pixels+1;
    if(hs)lines=lines+1;
    if(vs)frames=frames+1;
    if(h==399)begin h=0;v=(v+1)%512;end else h=h+1;
   end
  end
 endtask
 initial begin
  #1;reset_n=0;#2;if({rgb,de,hs,vs}!==0)$fatal(1,"reset output");
  #10;reset_n=1;
  check_cycles(409600);
  if(pixels!=153600 || lines!=1024 || frames!=2)$fatal(1,"frame totals");
  // Restart from an arbitrary active pixel and prove no partial first frame.
  reset_n=0;#1;if({rgb,de,hs,vs}!==0)$fatal(1,"asynchronous reset output");
  @(negedge clk);#2;reset_n=1;check_cycles(7000);
  if(!de)$fatal(1,"reset fixture not active");
  reset_n=0;#1;if({rgb,de,hs,vs}!==0)$fatal(1,"active reset output");
  @(negedge clk);#2;reset_n=1;check_cycles(7000);
  // Clock cessation holds a complete output word; no clock-loss recovery claim.
  clock_running=0;saved=rgb;#100;
  if(rgb!==saved || !de)$fatal(1,"stopped clock changed output");
  reset_n=0;#1;if({rgb,de,hs,vs}!==0)$fatal(1,"stopped clock reset");
  $display("PASS diagnostic raster: two complete frames 153600 pixels/1024 HS/2 VS, every coordinate/RGB, reset and disabled clocks");
  $finish;
 end
 initial begin #5000000;$fatal(1,"timeout");end
endmodule
