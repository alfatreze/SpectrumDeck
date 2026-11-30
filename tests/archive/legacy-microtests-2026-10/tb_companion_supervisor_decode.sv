`timescale 1ns/1ps
module tb_companion_supervisor_decode;
 reg clk=0;always #5 clk=~clk;
 reg reset_n=0;
 wire configured,fault,disabled;
 companion_diagnostic_supervisor #(.TRANSPORT_WINDOW(24'h500000),.CATALOG_WINDOW(24'h500001),
  .BUFFER_BASE(32'h60000000),.CLOCK_HZ(7000000),.PIXEL_HZ(12288000),.ROM_FILE("probe.hex"),.FONT_FILE("font.hex")) dut(
  .pico(clk),.sr(reset_n),.bridge_clk(clk),.bridge_reset_n(reset_n),.pixel_clk(clk),.pixel_reset_n(reset_n),.pad_key(32'b0),
  .grant(1'b0),.rejected(1'b0),.transport_busy(1'b0),.accepted(1'b0),.accepted_ticket(32'b0),
  .rvalid(1'b0),.rticket(32'b0),.rbytes(9'b0),.rerror(3'b0),.release_received(1'b0),.word_data(32'b0),
  .extension_selected(1'b0),.extension_ready(1'b0),.extension_data(32'b0),.configured(configured),.decode_fault(fault));
 companion_diagnostic_supervisor off(.pico(clk),.sr(reset_n),.bridge_clk(clk),.bridge_reset_n(reset_n),
  .pixel_clk(clk),.pixel_reset_n(reset_n),.pad_key(32'b0),.configured(disabled));
 reg [31:0] address=0,data=0;reg valid=0;reg [3:0] strobes=0;
 initial begin
  force dut.cpu_address=address;force dut.cpu_data=data;force dut.cpu_valid=valid;force dut.cpu_strobes=strobes;
  repeat(4)@(negedge clk);reset_n=1;repeat(4)@(negedge clk);
  if(!configured || disabled || off.cpu_reset_n!==0)$fatal(1,"configuration guard");
  address=32'h10000004;data=32'h12345678;strobes=15;valid=1;
  repeat(3)@(negedge clk);valid=0;repeat(2)@(negedge clk);
  if({dut.workram[3].ram.mem[1],dut.workram[2].ram.mem[1],dut.workram[1].ram.mem[1],dut.workram[0].ram.mem[1]}!==32'h12345678)$fatal(1,"byte banks");
  address=32'h10004004;data=32'hdeadbeef;valid=1;
  repeat(3)@(negedge clk);valid=0;
  if({dut.workram[3].ram.mem[1],dut.workram[2].ram.mem[1],dut.workram[1].ram.mem[1],dut.workram[0].ram.mem[1]}!==32'h12345678)$fatal(1,"RAM alias escaped");
  if(!fault || dut.cpu_read_data!==0)$fatal(1,"unmapped fault/zero");
  address=32'h00004000;strobes=0;valid=1;@(negedge clk);
  if(dut.rom.ce!==0)$fatal(1,"ROM alias escaped");
  reset_n=0;@(negedge clk);if(fault)$fatal(1,"fault reset");
  $display("PASS exact16KiB decode, byte banks, ROM/RAM aliases denied, unmapped zero/sticky fault, default configuration CPU held");$finish;
 end
endmodule
