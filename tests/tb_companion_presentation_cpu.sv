`timescale 1ns/1ps
module tb_companion_presentation_cpu;
 reg cpu_clk=0,pixel_clk=0,bridge_clk=0,reset_n=1;
 always #7 cpu_clk=~cpu_clk;always #5 pixel_clk=~pixel_clk;always #3 bridge_clk=~bridge_clk;
 wire valid,ready,trap;wire [31:0] address,wd,rd;wire [3:0] ws;
 wire rom_selected=address[31:28]==0;
 wire selected=address[31:8]==24'h500001;
 reg rom_ready;wire [31:0] rom_data,bus_data;wire bus_ready,bus_error;
 always @(posedge cpu_clk or negedge reset_n)
  if(!reset_n)rom_ready<=0;else rom_ready<=valid && rom_selected;
 sprom #(.aw(10),.dw(32),.MEM_INIT_FILE("probe.hex")) rom(
  cpu_clk,~reset_n,valid && rom_selected,1'b1,address[11:2],rom_data);
 assign ready=rom_selected ? rom_ready : selected ? bus_ready : valid;
 assign rd=rom_selected ? rom_data : bus_data;
 picorv32 #(.COMPRESSED_ISA(0),.ENABLE_MUL(0),.ENABLE_DIV(0)) cpu(
  .clk(cpu_clk),.resetn(reset_n),.trap(trap),.mem_valid(valid),.mem_ready(ready),
  .mem_addr(address),.mem_wdata(wd),.mem_wstrb(ws),.mem_rdata(rd),.irq(32'd0));
 reg [31:0] pad_key=0;wire [31:0] sampled;
 companion_diagnostic_pad pad(bridge_clk,reset_n,pad_key,cpu_clk,reset_n,sampled);
 wire publish,publish_ready,configured;wire [95:0] status,visible;
 companion_presentation_bus bus(cpu_clk,reset_n,selected,valid,address[7:0],wd,ws,
  bus_ready,bus_data,bus_error,sampled,configured,publish_ready,publish,status);
 wire [23:0] rgb;wire de,hs,vs,skip;
 companion_diagnostic_display #(.PIXEL_HZ(12288000),.FONT_FILE("font.hex")) display(
  .supervisor_clk(cpu_clk),.supervisor_reset_n(reset_n),.pixel_clk(pixel_clk),.pixel_reset_n(reset_n),
  .publish_valid(publish),.publish_ready(publish_ready),.publish_status(status),.visible_status(visible),
  .configured(configured),.video_rgb(rgb),.video_de(de),.video_hs(hs),.video_vs(vs),.video_skip(skip));
 integer publishes=0,faults=0;reg done=0;
 always @(posedge cpu_clk)if(reset_n)begin
  if(trap)$fatal(1,"CPU trap");
  if(publish)publishes<=publishes+1;
  if(valid && selected && bus_ready && bus_error)begin
   if(address!=32'h50000100 || ws!=1)$fatal(1,"unexpected presentation fault");faults<=faults+1;
  end
  if(valid && ready && address==32'h60000004 && |ws)pad_key<=32'h10000010;
  if(valid && ready && address==32'h60000000 && |ws)begin
   if(wd!=32'h1234abcd)$fatal(1,"CPU presentation observer failed %h",wd);
   done<=1;
  end
 end
 integer frame=-1,h,v,i,file_handle;reg [95:0] expected;
 initial begin #1;reset_n=0;#39;reset_n=1;end
 initial begin
  file_handle=$fopen("pixels.hex","w");wait(!reset_n);wait(reset_n);
  @(negedge pixel_clk);#1;while(!vs)begin @(negedge pixel_clk);#1;end
  h=0;v=0;
  for(i=0;i<614400;i=i+1)begin
   if(vs)frame=frame+1;
   case(frame)
    0:expected=0;
    1:expected=96'h000000010041123456780003;
    2:expected=96'h00000001010089abcdef0705;
    default:$fatal(1,"frame index");
   endcase
   if(visible!==expected)$fatal(1,"CPU frame snapshot mismatch %0d %h",frame,visible);
   if(de!==(h>=16 && h<336 && v>=16 && v<256) || hs!==(h==4) || vs!==(h==0 && v==0) || skip!==0)
    $fatal(1,"CPU presentation pixel control alignment");
   if(!de && rgb!==0)$fatal(1,"blank RGB leak");
   if(de)$fwrite(file_handle,"%06h\n",rgb);
   if(h==399)begin h=0;v=(v+1)%512;end else h=h+1;
   if(i<614399)begin @(negedge pixel_clk);#1;end
  end
  $fclose(file_handle);
  if(!done || publishes!=2 || faults!=1 || sampled!==32'h10000010)$fatal(1,"CPU presentation final counts");
  reset_n=0;#1;if({rgb,de,hs,vs}!==0 || visible!==0 || sampled!==0)$fatal(1,"joint reset");
  $display("PASS CPU presentation: actual Pico/synchronous ROM/bus/full typed pad CDC/status mailbox/three glyph-oracle frames; two publishes and one rejected partial write");$finish;
 end
 initial begin #7000000;$fatal(1,"CPU presentation timeout");end
endmodule
