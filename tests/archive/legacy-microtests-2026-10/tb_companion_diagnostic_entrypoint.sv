`timescale 1ns/1ps
// Ideal test clocks only; vendor PLLs are manifest inputs, not simulated here.
module companion_diagnostic_clocks(input clk_74a,pll_reset,output reg supervisor_clk=0,pixel_clk=0,pixel_clk_90=0,output reg supervisor_locked=0,pixel_locked=0);
 always #71 supervisor_clk=~supervisor_clk;
 always #41 pixel_clk=~pixel_clk;
 initial begin #20.5;forever #41 pixel_clk_90=~pixel_clk_90;end
 initial begin #1500;supervisor_locked=1;pixel_locked=1;end
endmodule
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,input [31:0] data_a,data_b,input wren_a,wren_b,output reg [31:0] q_a,q_b);
 reg [31:0] mem[0:255];reg [7:0] b_address;integer i;
 initial begin b_address=0;q_a=0;q_b=0;for(i=0;i<256;i=i+1)mem[i]=0;end
 always @(posedge clock_a)begin if(wren_a)mem[address_a[7:0]]<=data_a;q_a<=mem[address_a[7:0]];end
 always @(posedge clock_b)begin b_address<=address_b[7:0];if(wren_b)mem[address_b[7:0]]<=data_b;q_b<=mem[b_address];end
endmodule
module tb_companion_diagnostic_entrypoint;
 reg clk=0;always #7 clk=~clk;
 reg wr=0;reg [31:0] address=0,data=0,key=32'h10000000;
 wire [31:0] bridge_data;
 companion_diagnostic_core_top #(.SLOT_CONFIGURED(1),.CATALOG_SLOT(16'h345),
 .TRANSPORT_WINDOW(24'h500000),.CATALOG_WINDOW(24'h500001),.METADATA_WINDOW(24'h500002),
 .BUFFER_BASE(32'h60000000),.ROM_FILE("firmware.hex"),.FONT_FILE("font.hex")) dut(
 .clk_74a(clk),.clk_74b(clk),.bridge_addr(address),.bridge_wr(wr),.bridge_rd(1'b0),.bridge_wr_data(data),.bridge_rd_data(bridge_data),.cont1_key(key));
 for(genvar bank=0;bank<4;bank=bank+1)begin:poison
 initial for(integer n=0;n<4096;n=n+1)dut.island.workram[bank].ram.mem[n]=8'ha5;
 end
 reg [7:0] catalog[0:246];initial $readmemh("catalog.hex",catalog);
 integer cycles=0,commands=0,min_sp=32'h10004000,max_step=0,step_start=0;
 reg in_step=0;reg [31:0] return_pc=0;
 localparam [31:0] STEP_PC=32'hPLACEHOLDER_STEP, BSS_END=32'hPLACEHOLDER_BSS;
 always @(posedge dut.pico)if(dut.sr)begin
  cycles<=cycles+1;
  if(cycles%200000==0)$display("Entrypoint progress cycles=%0d commands=%0d visible=%h pc=%h",cycles,commands,dut.island.display.visible_status,dut.island.cpu.reg_pc);
  if(dut.cpu_trap || dut.decode_fault || dut.metadata_error)$fatal(1,"native entrypoint trap/decode/metadata error");
  if(dut.island.cpu.cpuregs[2]>=32'h10000000 && dut.island.cpu.cpuregs[2]<min_sp)min_sp<=dut.island.cpu.cpuregs[2];
  if(dut.cpu_valid && dut.cpu_ready && dut.island.cpu.mem_instr)begin
   if(dut.cpu_address==STEP_PC && !in_step)begin in_step<=1;step_start<=cycles;return_pc<=dut.island.cpu.cpuregs[1];end
   else if(in_step && dut.cpu_address==return_pc)begin in_step<=0;if(cycles-step_start>max_step)max_step<=cycles-step_start;end
  end
 end
 task host_write(input [31:0] a,d);
 begin @(negedge clk);address=a;data=d;wr=1;@(negedge clk);wr=0;repeat(5)@(negedge clk);end endtask
 integer cancel_pixels=0,first_pixels=0,reload_pixels=0,pixel_count=0,file;
 reg capture=0,b_pressed=0,reloaded=0;reg [95:0] captured_status;reg [1519:0] captured_titles;
 integer frame_kind=0,status_file;
 initial begin file=$fopen("pixels.hex","w");status_file=$fopen("frame-status.hex","w");end
 always @(negedge dut.pixel)begin
  #1;
  if(dut.pr)begin
   if(dut.video_vs)begin
    if(capture && pixel_count!=76800)$fatal(1,"entrypoint frame size");
    if(cancel_pixels==76800 && first_pixels==76800 && reload_pixels==76800)begin
     if(commands!=41 || dut.busy || !dut.front_idle || min_sp<BSS_END)$fatal(1,"entrypoint ownership/stack");
     $fclose(file);$fclose(status_file);
     $display("PASS marker-free diagnostic entrypoint/core: canceled late header/drain/neutral-A CRC retry/runtime same-size008A, commands=%0d cycles=%0d stack=%0d maxstep=%0d",commands,cycles,32'h10004000-min_sp,max_step);$finish;
    end
    captured_status=dut.island.display.visible_status;captured_titles=dut.island.display.visible_titles;
    frame_kind=(captured_status[7:0]==6 && b_pressed && commands>=1 && !cancel_pixels)?1:
     (captured_status[7:0]==3 && captured_status[47:16]==21 && !first_pixels)?2:
     (captured_status[7:0]==3 && captured_status[47:16]==41 && !reload_pixels)?3:0;
    capture=frame_kind!=0;pixel_count=0;
    if(capture)begin
     if(frame_kind==1)begin if(captured_status[15:8]!=6 || captured_status[95:64]!=0)$fatal(1,"cancel fields");end
     else if(captured_status[15:8]!=0 || (captured_status[95:64]!=1 || captured_status[63:48]!=64))$fatal(1,"READY extent/rows/selection");
     $fwrite(status_file,"%024h\n",captured_status);
    end
   end
   if(capture && (dut.island.display.visible_status!==captured_status || dut.island.display.visible_titles!==captured_titles))$fatal(1,"entrypoint publication tore");
   if(!dut.video_de && dut.video_rgb!==0)$fatal(1,"entrypoint blank RGB");
   if(capture && dut.video_de)begin
    $fwrite(file,"%06h\n",dut.video_rgb);pixel_count=pixel_count+1;
    case(frame_kind)1:cancel_pixels=cancel_pixels+1;2:first_pixels=first_pixels+1;3:reload_pixels=reload_pixels+1;endcase
   end
  end
 end
 initial begin
  wait(dut.bridge.target_0===32'h636d0140);
  if(dut.request_run || dut.cpu_running)$fatal(1,"ready waits for CPU");
  host_write(32'hf8001000,32'h6f6b0000);
  host_write(32'hf8002000,32'h345);host_write(32'hf8002004,247);host_write(32'hf8000000,32'h434d008f);
  host_write(32'hf8000000,32'h434d0011);
  wait(cancel_pixels==76800);key=32'h10000000;repeat(1000)@(negedge dut.pico);key=32'h10000010;
  wait(first_pixels==76800);reloaded=1;
  host_write(32'hf8000020,32'h345);host_write(32'hf8000024,247);host_write(32'hf8000000,32'h434d008a);
 end
 integer count,offset;
 initial begin
  wait(dut.sr);
  forever begin
   @(posedge dut.accepted_bridge);
   wait(dut.bridge.target_0[31:16]===16'h636d);
   if(dut.bridge.target_0[15:0]!=16'h181 || dut.bridge.target_20!=32'h345 || dut.bridge.target_28!=32'h60000000)$fatal(1,"entrypoint native descriptor");
   count=dut.bridge.target_2C;offset=dut.bridge.target_24;
   if(count<1 || count>256 || offset+count>247)$fatal(1,"entrypoint bounded catalog extent");
   if(commands==0)begin repeat(200)@(negedge dut.pico);key=32'h10000020;b_pressed=1;repeat(1000)@(negedge dut.pico);end
   host_write(32'hf8001000,32'h62750000);
   for(integer n=0;n<count;n=n+4)begin
    host_write(32'h60000000+n,{catalog[offset+n],(n+1<count?catalog[offset+n+1]:8'b0),(n+2<count?catalog[offset+n+2]:8'b0),(n+3<count?catalog[offset+n+3]:8'b0)});
   end
   host_write(32'hf8001000,32'h6f6b0000);commands=commands+1;
  end
 end
 initial begin #600000000;$fatal(1,"entrypoint timeout");end
endmodule
