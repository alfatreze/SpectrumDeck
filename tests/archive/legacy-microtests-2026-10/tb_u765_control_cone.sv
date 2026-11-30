// SPDX-License-Identifier: MIT
// Finite seeded-state comparison. No native image/APF/device qualification.
`timescale 1ns/1ps
module tb_u765_control_cone;
 reg clk=0;always #5 clk=~clk;
 reg ce=0,reset=1,nrd=1,nwr=1;
 wire [7:0] data0,data1,buffer0,buffer1;
 wire [31:0] lba0,lba1;wire [1:0] rd0,rd1,wr0,wr1;
 u765 base(.clk_sys(clk),.ce(ce),.reset(reset),.ready(2'b11),.motor(2'b00),.available(2'b11),.fast(1'b1),.a0(1'b1),.nRD(nrd),.nWR(nwr),.din(8'h5a),.dout(data0),.img_mounted(2'b00),.img_wp(1'b0),.img_size(32'd100000),.sd_lba(lba0),.sd_rd(rd0),.sd_wr(wr0),.sd_ack(1'b0),.sd_buff_addr(9'b0),.sd_buff_dout(8'hc3),.sd_buff_din(buffer0),.sd_buff_wr(1'b0));
 u765_byte_predicate dut(.clk_sys(clk),.ce(ce),.reset(reset),.ready(2'b11),.motor(2'b00),.available(2'b11),.fast(1'b1),.a0(1'b1),.nRD(nrd),.nWR(nwr),.din(8'h5a),.dout(data1),.img_mounted(2'b00),.img_wp(1'b0),.img_size(32'd100000),.sd_lba(lba1),.sd_rd(rd1),.sd_wr(wr1),.sd_ack(1'b0),.sd_buff_addr(9'b0),.sd_buff_dout(8'hc3),.sd_buff_din(buffer1),.sd_buff_wr(1'b0));
 `define SEED(p,v) base.fdc_test.p=v;dut.fdc_test.p=v;
 `define EXT(p,v) base.p=v;dut.p=v;
 `define STATE(n) base.state=base.n;dut.state=dut.n;
 integer loads=0,read_cases=0,write_cases=0,checks=0;
 bit owned=0;
 task step;
  @(posedge clk);#1;
  if ({data0,buffer0,lba0,rd0,wr0} !== {data1,buffer1,lba1,rd1,wr1} ||
      base.state != dut.state || base.buff_addr != dut.buff_addr ||
      base.buff_wait != dut.buff_wait || base.buff_wr != dut.buff_wr ||
      base.fdc_test.i_bytes_to_read != dut.fdc_test.i_bytes_to_read ||
      base.fdc_test.i_sector_size != dut.fdc_test.i_sector_size ||
      base.fdc_test.i_seek_pos != dut.fdc_test.i_seek_pos ||
      base.fdc_test.i_timeout != dut.fdc_test.i_timeout ||
      base.m_status != dut.m_status || base.m_data != dut.m_data)
   $fatal(1,"Controller comparison mismatch check=%0d",checks);
  if(owned && dut.fdc_test.i_bytes_done != (dut.fdc_test.i_bytes_to_read==0))
   $fatal(1,"Byte count/predicate mismatch count=%0d",dut.fdc_test.i_bytes_to_read);
  if(owned && dut.fdc_test.i_bytes_three !== (17'({dut.fdc_test.i_bytes_to_read,1'b0})+17'(dut.fdc_test.i_bytes_to_read)))
   $fatal(1,"Triple predicate mismatch");
  if(owned && (dut.fdc_test.i_sector_live !== (dut.fdc_test.i_sector_size!=0) || dut.fdc_test.i_timeout_done !== (dut.fdc_test.i_timeout==0)))
   $fatal(1,"Sector/timeout predicate mismatch");
  checks++;
 endtask
 initial begin
  repeat(3)step();
  // Every eight-bit size code and DTL value, using actual load assignment.
  for(integer n=0;n<256;n++)for(integer dtl=0;dtl<256;dtl++)begin
   @(negedge clk);reset=0;ce=1;
   `STATE(COMMAND_RW_DATA_EXEC4)
   `SEED(i_rtrack,1) `SEED(i_current_sector,1) `SEED(i_r,1) `SEED(i_sk,0)
   `SEED(i_n,8'(n)) `SEED(i_dtl,8'(dtl))
   owned=1;step();loads++;
   // Earliest next enabled consumption; completion must beat timeout.
   @(negedge clk);`STATE(COMMAND_RW_DATA_EXEC6) `EXT(sd_busy,0) `EXT(buff_wait,0)
   `SEED(i_timeout,0) dut.fdc_test.i_timeout_done=1; `SEED(i_write,0)
   step();
   if (dut.fdc_test.i_bytes_to_read==0 && dut.state!=dut.COMMAND_RW_DATA_EXEC8)
    $fatal(1,"Completion lost priority to timeout");
   if((dtl&63)==0)begin
    @(negedge clk);ce=0;step();
    @(negedge clk);reset=1;ce=1;step();
   end
  end
  // Exhaust all count values through actual read and write consumption states.
  // Count and correlated predicate are seeded consistently for this transition
  // matrix; the load sweep above establishes the relation without seeding it.
  for(integer kind=0;kind<2;kind++)for(integer count=0;count<65536;count++)begin
   @(negedge clk);reset=0;ce=1;nrd=0;nwr=1;
   `EXT(ds0,1'(count&1)) `EXT(sd_busy,0) `EXT(buff_wait,0)
   `EXT(buff_addr,9'(count))
   `SEED(i_bytes_to_read,16'(count))
   dut.fdc_test.i_bytes_done=(count==0);
   dut.fdc_test.i_bytes_three=17'(count*3);
   dut.fdc_test.i_sector_live=(16'(count^16'h5a5a)!=0);
   dut.fdc_test.i_timeout_done=0;
   `SEED(i_sector_size,16'(count^16'h5a5a))
   `SEED(i_seek_pos,32'hffffff00+32'(count&255))
   `SEED(i_timeout,20'd100) `SEED(i_write,1'(kind))
   `SEED(old_rd,0) `EXT(m_status,8'h80)
   if(kind==0)begin `STATE(COMMAND_RW_DATA_EXEC6) end
   else begin `STATE(COMMAND_RW_DATA_EXEC7) end
   step();
   if(kind==0)read_cases++;else write_cases++;
  end
  // New command after reset must replace the old predicate, including zero.
  for(integer i=0;i<32;i++)begin
   @(negedge clk);reset=1;ce=1;step();
   @(negedge clk);reset=0;ce=0;step();
   @(negedge clk);ce=1;`STATE(COMMAND_RW_DATA_EXEC4)
   `SEED(i_rtrack,1) `SEED(i_current_sector,1) `SEED(i_r,1) `SEED(i_sk,0)
   `SEED(i_n,0) `SEED(i_dtl,8'(i&1)) step();
  end
  $display("PASS actual paired FDC loads=%0d reads=%0d writes=%0d checks=%0d; zero/timeout priority, CE/reset hold, first consumption",loads,read_cases,write_cases,checks);
  $finish;
 end
endmodule
