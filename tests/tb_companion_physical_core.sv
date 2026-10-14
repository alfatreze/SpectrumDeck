`timescale 1ns/1ps
// Ideal test clocks only; vendor PLLs are manifest inputs, not simulated here.
module companion_diagnostic_clocks(input clk_74a,pll_reset,output reg supervisor_clk=0,pixel_clk=0,pixel_clk_90=0,output reg supervisor_locked=0,pixel_locked=0);
 always #71 supervisor_clk=pll_reset ? 0 : ~supervisor_clk;
 always #41 pixel_clk=pll_reset ? 0 : ~pixel_clk;
 initial begin #20.5;forever #41 pixel_clk_90=pll_reset ? 0 : ~pixel_clk_90;end
 always @(posedge clk_74a)begin
  if(pll_reset)begin supervisor_locked<=0;pixel_locked<=0;end
  else begin supervisor_locked<=1;pixel_locked<=1;end
 end
endmodule
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,input [31:0] data_a,data_b,input wren_a,wren_b,output reg [31:0] q_a,q_b);
 reg [31:0] mem[0:255];reg [7:0] b_address;integer i;
 initial begin b_address=0;q_a=0;q_b=0;for(i=0;i<256;i=i+1)mem[i]=0;end
 always @(posedge clock_a)begin if(wren_a)mem[address_a[7:0]]<=data_a;q_a<=mem[address_a[7:0]];end
 always @(posedge clock_b)begin b_address<=address_b[7:0];if(wren_b)mem[address_b[7:0]]<=data_b;q_b<=mem[b_address];end
endmodule
module tb_companion_physical_core;
 reg clk=0;always #7 clk=~clk;
 reg bridge_wr=0,bridge_rd=0;reg [31:0] bridge_address=0,bridge_data=0;
 wire [31:0] bridge_result;
 companion_diagnostic_core_top #(.SLOT_CONFIGURED(1),.CATALOG_SLOT(16'h345),
 .TRANSPORT_WINDOW(24'h500000),.CATALOG_WINDOW(24'h500001),.METADATA_WINDOW(24'h500002),
 .BUFFER_BASE(32'h60000000),.ROM_FILE("spin.hex"),.FONT_FILE("font.hex")) dut(
 .clk_74a(clk),.clk_74b(clk),.bridge_addr(bridge_address),.bridge_wr(bridge_wr),.bridge_rd(bridge_rd),
 .bridge_wr_data(bridge_data),.bridge_rd_data(bridge_result),.cont1_key(32'h10000000));
 companion_diagnostic_core_top disabled(.clk_74a(clk),.clk_74b(clk),.bridge_addr(32'b0),.bridge_wr(1'b0),.bridge_rd(1'b0),.bridge_wr_data(32'b0),.cont1_key(32'b0));
 reg cpu_valid=0;reg [31:0] cpu_address=0,cpu_data=0;reg [3:0] cpu_strobes=0;
 initial begin
  force dut.island.cpu_valid=cpu_valid;force dut.island.cpu_address=cpu_address;
  force dut.island.cpu_data=cpu_data;force dut.island.cpu_strobes=cpu_strobes;
 end
 task host_write(input [31:0] a,d);
 begin @(negedge clk);bridge_address=a;bridge_data=d;bridge_wr=1;@(negedge clk);bridge_wr=0;repeat(5)@(negedge clk);end endtask
 task cpu_write(input [7:0] a,input [31:0] d);
 integer guard;
 begin @(negedge dut.pico);cpu_address=32'h50000000+a;cpu_data=d;cpu_strobes=15;cpu_valid=1;guard=0;
 while(!dut.cpu_ready && guard<100)begin @(negedge dut.pico);guard=guard+1;end
 if(!dut.cpu_ready || dut.island.bus_error)$fatal(1,"CPU-style write %h",a);
 cpu_valid=0;cpu_strobes=0;repeat(2)@(negedge dut.pico);end endtask
 task cpu_read(input [31:0] a,output [31:0] d);
 integer guard;
 begin @(negedge dut.pico);cpu_address=a;cpu_strobes=0;cpu_valid=1;guard=0;
 while(!dut.cpu_ready && guard<100)begin @(negedge dut.pico);guard=guard+1;end
 if(!dut.cpu_ready)$fatal(1,"CPU-style read %h",a);
 d=dut.island.cpu_read_data;cpu_valid=0;repeat(2)@(negedge dut.pico);end endtask
 reg [31:0] result,ticket;integer n;
 initial begin
 repeat(65535)@(negedge clk);
 if(dut.cold_ready || dut.startup_complete || dut.br || dut.sr || !dut.pll_reset)$fatal(1,"cold released early");
 repeat(250)@(negedge clk);
 if(!dut.healthy || !dut.island_configured || dut.request_run || dut.cpu_running)$fatal(1,"boot configuration");
 if(disabled.STATIC_VALID || disabled.island.cpu_reset_n)$fatal(1,"default enabled");
 if(dut.cram0_we_n!==1 || dut.dram_dqm!==3 || dut.aux_sda!==1'bz)$fatal(1,"inactive pins");
 n=0;while(dut.bridge.target_0!==32'h636d0140 && n<100)begin @(negedge clk);n=n+1;end
 if(dut.bridge.target_0!==32'h636d0140)$fatal(1,"ready before Reset Exit");
 host_write(32'hf8001000,32'h6f6b0000);repeat(20)@(negedge clk);
 if(dut.receipt_valid)$fatal(1,"Ready response mistaken for DSO receipt");
 host_write(32'hf8002000,32'h345);host_write(32'hf8002004,247);host_write(32'hf8000000,32'h434d008f);
 host_write(32'hf8000000,32'h434d0011);repeat(100)@(negedge dut.pico);
 if(!dut.cpu_running)$fatal(1,"CPU release");
 cpu_read(32'h50000200,result);if(result!=11)$fatal(1,"metadata snapshot flags");
 cpu_read(32'h50000208,result);if(result!=247)$fatal(1,"metadata snapshot size");
 cpu_write(0,32'h345);cpu_write(4,32'h1234);cpu_write(8,32'hbaba);cpu_write(12,4);cpu_write(16,1);
 n=0;while(dut.bridge.target_0!==32'h636d0181 && n<200)begin @(negedge clk);n=n+1;end
 if(dut.bridge.target_0!==32'h636d0181 || dut.bridge.target_20!==32'hbaba0345 || dut.receipt_valid)$fatal(1,"actual read48/receipt epoch");
 host_write(32'h60000000,32'h11223344);host_write(32'hf8001000,32'h62750000);
 repeat(30)@(negedge dut.pico);if(dut.host_finished || dut.rvalid)$fatal(1,"busy treated as completion");
 host_write(32'hf8001000,32'h6f6b0000);repeat(80)@(negedge dut.pico);
 if(!dut.rvalid || !dut.host_finished || !dut.busy)$fatal(1,"result receipt/buffer ownership");
 cpu_read(32'h50000018,ticket);cpu_write(32, ticket);cpu_write(36,0);cpu_read(32'h50000028,result);
 if(result!=8'h11)$fatal(1,"guarded payload byte");
 cpu_write(16,2);repeat(100)@(negedge dut.pico);
 if(dut.busy || !dut.front_idle)$fatal(1,"receipt/release drain");
 // A new acceptance must revoke the old held receipt before any completion.
 cpu_write(0,32'h345);cpu_write(4,0);cpu_write(8,0);cpu_write(12,4);cpu_write(16,1);
 repeat(40)@(negedge dut.pico);if(dut.host_finished || dut.receipt_valid)$fatal(1,"stale receipt reused");
 host_write(32'hf8000000,32'h434d0010);repeat(20)@(negedge dut.pico);
 if(!dut.busy || !dut.cpu_running || !dut.br || !dut.sr)$fatal(1,"occupied Reset Enter erased lifetime");
 host_write(32'h60000000,32'h55667788);host_write(32'hf8001000,32'h6f6b0000);repeat(120)@(negedge dut.pico);
 if(dut.busy || dut.cpu_running)$fatal(1,"cancel/drain/stop");
 host_write(32'hf8000000,32'h434d0011);repeat(100)@(negedge dut.pico);
 cpu_write(0,32'h345);cpu_write(4,0);cpu_write(8,0);cpu_write(12,4);cpu_write(16,1);
 repeat(40)@(negedge dut.pico);
 if(!dut.busy || !dut.transport.payload_owned)$fatal(1,"fault fixture not occupied");
 force dut.clocks.supervisor_locked=0;repeat(20)@(negedge clk);
 if(!dut.clock_fault || !dut.pll_reset || !dut.br || !dut.sr)$fatal(1,"lock loss silently reset transport");
 release dut.clocks.supervisor_locked;
 repeat(30)@(negedge clk);
 if(!dut.clock_fault || !dut.pll_reset || !dut.startup_complete || !dut.sr || !dut.pr || !dut.busy || !dut.transport.payload_owned)$fatal(1,"terminal fault recovered or lost ownership");
 if(dut.pico || dut.pixel || dut.pixel90)$fatal(1,"modeled PLL clocks not stopped");
 $display("PASS diagnostic core boundary: 65536-edge cold hold, safe/default pins, hardware ready before Exit, actual metadata/read48/guarded copy/result receipt epochs/release, occupied Enter cancellation/drain, terminal lock loss with stopped modeled PLL clocks and retained occupied lifetime");$finish;
 end
 initial begin #2000000;$fatal(1,"physical core fixture timeout");end
endmodule
