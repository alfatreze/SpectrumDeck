`timescale 1ns/1ps
module tb_supervisor_osd_port;
 reg clk_sys=0;always #5 clk_sys=~clk_sys;
 reg clk_pico=0;always #71 clk_pico=~clk_pico;
 reg pix_clk=0;always #19 pix_clk=~pix_clk;
 reg pico_reset_n=0,pico_mem_valid=0,pico_mem_ready=0;
 reg [31:0] pico_address=0,pico_mem_wr=0;reg [3:0] pico_mem_wstrb=0;
 reg [14:0] osd_address=0;wire osd_out;
 `include "osd-wiring-under-test.svh"
 integer write_edges=0;
 always @(posedge clk_pico)if(osd_ram_we)write_edges<=write_edges+1;
 task transaction(input [31:0] address,data,input [3:0] strobes,input [31:0] expected);
  integer timeout,before_writes;
  begin
   @(negedge clk_pico);pico_address=address;pico_mem_wr=data;pico_mem_wstrb=strobes;pico_mem_valid=1;
   timeout=0;
   while(!osd_response_ready)begin
    @(negedge clk_pico);timeout=timeout+1;
    if(timeout>30)$fatal(1,"OSD ready timeout");
   end
   if(strobes==0 && osd_response_data!==expected)$fatal(1,"Stale/incorrect read %h got%h expected%h",address,osd_response_data,expected);
   before_writes=write_edges;
   repeat(5)begin
    @(negedge clk_pico);
    if(!osd_response_ready || (strobes==0 && osd_response_data!==expected))$fatal(1,"Held response changed");
   end
   if(before_writes!=write_edges)$fatal(1,"Held store repeated");
   pico_mem_ready=1;@(negedge clk_pico);pico_mem_ready=0;pico_mem_valid=0;
   @(negedge clk_pico);
  end
 endtask
 initial begin
  repeat(3)@(negedge clk_pico);pico_reset_n=1;
  transaction(32'h20000010,0,0,32'hcc_a7_82_5d);
  transaction(32'h20000010,32'h87654321,15,0);
  transaction(32'h20000010,0,0,32'h87654321);
  transaction(32'h20000010,32'h00ab0000,4,0);
  transaction(32'h20000010,0,0,32'h87ab4321);
  transaction(32'h20000ffc,32'h01234567,15,0);
  transaction(32'h20000ffc,0,0,32'h01234567);
  // Changed request must cancel a pending publication and start a fresh read.
  @(negedge clk_pico);pico_address=32'h20000010;pico_mem_wstrb=0;pico_mem_valid=1;
  repeat(3)@(negedge clk_pico);pico_address=32'h20000ffc;
  transaction(32'h20000ffc,0,0,32'h01234567);
  // Reset during a read clears ready, without modifying initialized RAM.
  @(negedge clk_pico);pico_address=32'h20000010;pico_mem_valid=1;
  repeat(2)@(negedge clk_pico);pico_reset_n=0;
  repeat(2)@(negedge clk_pico);
  if(osd_response_ready || osd_ram_we)$fatal(1,"Reset failed");
  pico_mem_valid=0;pico_reset_n=1;
  transaction(32'h20000010,0,0,32'h87ab4321);
  // Independently clocked bit port retains little-endian byte/bit mapping.
  for(integer bit_index=0;bit_index<32;bit_index=bit_index+1)begin
   @(negedge pix_clk);osd_address=15'h80+bit_index;
   repeat(3)@(negedge pix_clk);
   if(osd_out!==((32'h87ab4321>>bit_index)&1))$fatal(1,"Video bit mapping");
  end
  $display("PASS OSD held/cancel/reset/boundary/lane/video contract %0d physical writes",write_edges);$finish;
 end
 initial begin #1000000;$fatal(1,"Protocol timeout");end
endmodule
