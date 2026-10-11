// SPDX-License-Identifier: MIT
module tb_u765_weak;
 reg clk=0;always #5 clk=~clk;
 reg ce=0,reset=1;
 u765 dut(.clk_sys(clk),.ce(ce),.reset(reset),.ready(2'b11),.motor(2'b00),.available(2'b11),.fast(1'b1),.a0(1'b0),.nRD(1'b1),.nWR(1'b1),.din(8'b0),.img_mounted(2'b00),.img_wp(1'b0),.img_size(32'd100000),.sd_ack(1'b0),.sd_buff_addr(9'b0),.sd_buff_dout(8'b0),.sd_buff_wr(1'b0));
 task step;@(posedge clk);#1;endtask
 integer cases=0;
 reg [31:0] seek;reg [15:0] bytes;
 initial begin
  repeat(3)step();@(negedge clk);reset=0;
  for(integer drive=0;drive<2;drive++)begin
   for(integer length=128;length<=8192;length=length*2)begin
    for(integer versions=2;versions<=4;versions++)begin
     for(integer target=0;target<versions;target++)begin
      @(negedge clk);ce=0;reset=0;
      dut.ds0=1'(drive);dut.hds=0;dut.sd_busy=0;
      dut.fdc_test.image_edsk[drive]=1;
      dut.fdc_test.i_bytes_to_read=16'(length);dut.fdc_test.i_sector_size=16'(length*versions);
      dut.fdc_test.i_seek_pos=32'hfffff000;dut.fdc_test.i_weak_sector=0;
      dut.fdc_test.next_weak_sector[drive]=3'(target);dut.state=dut.COMMAND_RW_DATA_EXEC_WEAK;
      for(integer advance=0;advance<=target;advance++)begin
       // Disabled intervening edge must hold both relevant register groups.
       seek=dut.fdc_test.i_seek_pos;bytes=dut.fdc_test.i_bytes_to_read;
       step();if(dut.fdc_test.i_seek_pos!=seek||dut.fdc_test.i_bytes_to_read!=bytes)$fatal(1,"CE-off registers changed");
       @(negedge clk);ce=1;step();
       if(dut.fdc_test.i_seek_pos!=32'(32'hfffff000+length*((advance<target)?advance+1:target)))$fatal(1,"Weak seek arithmetic mismatch");
       if(dut.fdc_test.i_bytes_to_read!=length)$fatal(1,"Weak selection changed byte count");
       @(negedge clk);ce=0;
      end
      if(dut.state!=dut.COMMAND_RW_DATA_EXEC5)$fatal(1,"Weak selection did not finish");
      // Reset is an always-clocked branch, but does not modify these groups.
      seek=dut.fdc_test.i_seek_pos;bytes=dut.fdc_test.i_bytes_to_read;
      reset=1;ce=1;step();if(dut.fdc_test.i_seek_pos!=seek||dut.fdc_test.i_bytes_to_read!=bytes)$fatal(1,"Reset changed relevant groups");
      @(negedge clk);reset=0;ce=0;step();
      if(dut.fdc_test.i_seek_pos!=seek||dut.fdc_test.i_bytes_to_read!=bytes)$fatal(1,"Post-reset disabled edge changed groups");
      cases=cases+1;
     end
    end
   end
  end
  // Exercise the write-consumption branch that updates both groups together.
  for(integer i=1;i<=32;i++)begin
   @(negedge clk);ce=0;dut.state=dut.COMMAND_RW_DATA_EXEC7;
   dut.fdc_test.i_sector_size=100;dut.fdc_test.i_bytes_to_read=16'(i);
   dut.fdc_test.i_seek_pos=32'hffffffff;dut.buff_addr=0;
   step();if(dut.fdc_test.i_seek_pos!=32'hffffffff||dut.fdc_test.i_bytes_to_read!=i)$fatal(1,"Write CE-off hold failed");
   @(negedge clk);ce=1;step();
   if(dut.fdc_test.i_seek_pos!=0||dut.fdc_test.i_bytes_to_read!=i-1)$fatal(1,"Write increment/decrement failed");
  end
  $display("PASS %0d weak-sector drive/length/version cases + 32 write boundaries; CE-off and reset hold",cases);$finish;
 end
endmodule
