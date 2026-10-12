// SPDX-License-Identifier: MIT
module tb_u765_offset_predicate;
 reg clk=0;always #5 clk=~clk;
 reg [15:0] data=0;reg [9:0] address=0;reg wr=0,reset=0;
 u765 dut(.clk_sys(clk),.ce(1'b0),.reset(reset),.ready(2'b11),.motor(2'b11),.available(2'b11),.fast(1'b1),.a0(1'b0),.nRD(1'b1),.nWR(1'b1),.din(8'b0),.img_mounted(2'b00),.img_wp(1'b0),.img_size(32'b0),.sd_ack(1'b0),.sd_buff_addr(9'b0),.sd_buff_dout(8'b0),.sd_buff_wr(1'b0));
 integer writes=0,reads=0;
 task drive;
  @(negedge clk);dut.ds0=address[9];dut.image_track_offsets_addr=address[8:0];dut.image_track_offsets_wr=wr;dut.image_track_offsets_out=data;
 endtask
 task check;
  @(posedge clk);#1;
  if(dut.image_track_offsets_in!==data || dut.image_track_offset_present!==(data!=0))$fatal(1,"Offset response data/tag latency mismatch address=%0d wr=%b data=%h got=%h flag=%b",address,wr,data,dut.image_track_offsets_in,dut.image_track_offset_present);
 endtask
 initial begin
  // Every word value covers write-through including zero and highest-bit-only.
  for(integer v=0;v<65536;v++)begin
   data=16'(v);address=10'(v);wr=1;drive();check();writes++;
   wr=0;drive();check();reads++;
  end
  // All addresses/drives including boundaries; preserve content across reset.
  for(integer a=0;a<1024;a++)begin
   address=10'(a);data=16'(a*37);wr=1;drive();check();writes++;
   wr=0;drive();check();reads++;
   reset=1;drive();check();reset=0;drive();check();
  end
  $display("PASS offset data/predicate writes=%0d reads=%0d addresses=1024 reset-read checks=2048",writes,reads);$finish;
 end
endmodule
