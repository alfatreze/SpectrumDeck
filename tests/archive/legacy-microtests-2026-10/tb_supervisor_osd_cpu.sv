`timescale 1ns/1ps
module tb_supervisor_osd_cpu #(parameter REAL_FIRMWARE=0, NATIVE_GRAPHICS=0);
 reg clk_sys=0;always #5 clk_sys=~clk_sys;
 reg clk_pico=0;always #71 clk_pico=~clk_pico;
 reg pix_clk=0;always #19 pix_clk=~pix_clk;
 reg pico_reset_n=0,pico_mem_ready=0;
 wire pico_mem_valid,trap;wire [31:0] pico_address,pico_mem_wr;
 wire [3:0] pico_mem_wstrb;
 wire mmio_read=0,mmio_response_ready=1;
 wire [31:0] mmio_response_data=0;
 wire [14:0] osd_address=15'h1298;wire osd_out;
 `include "osd-wiring-under-test.svh"
 `include "ready-under-test.svh"
 wire [31:0] pico_rom_dout,pico_workram_dout;
 reg [31:0] pico_mem_rd;
 `include "mux-under-test.svh"
 sprom #(.aw(12),.dw(32),.MEM_INIT_FILE(REAL_FIRMWARE?"firmware.hex":"probe.hex")) rom(clk_pico,~pico_reset_n,pico_mem_valid&&pico_address[31:28]==0,1'b1,pico_address[13:2],pico_rom_dout);
 for(genvar b=0;b<4;b=b+1)begin:ram
  spram #(.aw(12),.dw(8)) memory(clk_pico,~pico_reset_n,pico_mem_valid&&pico_address[31:28]==1,pico_mem_wstrb[b],1'b1,pico_address[13:2],pico_mem_wr[b*8+:8],pico_workram_dout[b*8+:8]);
  initial for(integer i=0;i<4096;i=i+1)memory.mem[i]=0;
 end
 picorv32 #(.COMPRESSED_ISA(1),.ENABLE_IRQ(1),.ENABLE_MUL(1),.ENABLE_DIV(1)) cpu(
 .clk(clk_pico),.resetn(pico_reset_n),.trap(trap),.mem_valid(pico_mem_valid),
 .mem_ready(pico_mem_ready),.mem_addr(pico_address),.mem_wdata(pico_mem_wr),
 .mem_wstrb(pico_mem_wstrb),.mem_rdata(pico_mem_rd),.irq(32'b0));
 reg [7:0] border_expected[0:31];
 initial $readmemh("border-expected.hex",border_expected);
 integer cycles=0,reads=0,writes=0;
 always @(posedge clk_pico)if(pico_reset_n)begin
  cycles<=cycles+1;
  if(trap || cycles>1500000)$fatal(1,"OSD CPU trap/timeout pc=%h",cpu.reg_pc);
  if(pico_mem_valid&&pico_mem_ready)begin
   if(osd_request)begin
    if(!osd_response_ready)$fatal(1,"Premature OSD ready");
    if(pico_mem_wstrb==0)reads<=reads+1;else writes<=writes+1;
   end
   if((!REAL_FIRMWARE && pico_address==32'h30000000 && pico_mem_wstrb!=0) ||
      (REAL_FIRMWARE && !NATIVE_GRAPHICS && pico_address==32'h30000200 && pico_mem_wstrb==15 && pico_mem_wr[0]) ||
      (REAL_FIRMWARE && NATIVE_GRAPHICS && pico_address==32'h300000e4 && pico_mem_wstrb==15 && pico_mem_wr==0))begin
    if(!REAL_FIRMWARE && (pico_mem_wr!=32'h600d600d || reads!=8196 || writes!=8194))$fatal(1,"OSD probe failed %h reads%0d writes%0d",pico_mem_wr,reads,writes);
    if(NATIVE_GRAPHICS)begin
     if(writes<4096)$fatal(1,"Native graphics did not clear OSD");
     for(integer g=0;g<32;g=g+1)begin
      integer address;
      address=(g<16?0:120*32)+(g%8)*32+((g/8)%2==1?31:0);
      if(osdram.memory[address]!==border_expected[g])$fatal(1,"Native corner glyph mismatch address%0d got%h expected%h",address,osdram.memory[address],border_expected[g]);
     end
    end
    $display("PASS OSD actual Pico native=%0d graphics=%0d reads=%0d writes=%0d",REAL_FIRMWARE,NATIVE_GRAPHICS,reads,writes);$finish;
   end
  end
 end
 initial begin repeat(5)@(negedge clk_pico);pico_reset_n=1;end
endmodule
