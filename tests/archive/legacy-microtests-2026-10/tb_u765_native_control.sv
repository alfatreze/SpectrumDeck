// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
// Actual command/scanner/RAM paths; synthetic finite DSK images and ideal SD host.
module tb_u765_native_control;
 parameter integer CYCLE_PARAM=100;
 parameter bit SPEEDLOCK_PARAM=0;
 parameter bit PROTECTED_PROFILE=0;
 bit protected_mode=0;
 reg clk=0;always #5 clk=~clk;
 reg ce=0;always @(negedge clk)ce=~ce;
 reg reset=1,nrd=1,nwr=1;reg[7:0] din=0;reg[1:0] mounted=0;
 reg ack=0,bwr=0;reg[8:0] baddr=0;reg[7:0] bdata=0;
 wire[7:0] dout,cdout,sdin,csdin;wire[1:0] rd,crd,wr,cwr;wire[31:0] lba,clba;
 u765 #(.CYCLES(CYCLE_PARAM),.SPECCY_SPEEDLOCK_HACK(SPEEDLOCK_PARAM)) dut(.clk_sys(clk),.ce(ce),.reset(reset),.ready(2'b11),.motor(2'b11),.available(2'b11),.fast(1'b1),.a0(1'b1),.nRD(nrd),.nWR(nwr),.din(din),.dout(dout),.img_mounted(mounted),.img_wp(1'b0),.img_size(32'd8192),.sd_rd(rd),.sd_wr(wr),.sd_lba(lba),.sd_ack(ack),.sd_buff_addr(baddr),.sd_buff_dout(bdata),.sd_buff_din(sdin),.sd_buff_wr(bwr));
 u765_byte_predicate #(.CYCLES(CYCLE_PARAM),.SPECCY_SPEEDLOCK_HACK(SPEEDLOCK_PARAM)) candidate(.clk_sys(clk),.ce(ce),.reset(reset),.ready(2'b11),.motor(2'b11),.available(2'b11),.fast(1'b1),.a0(1'b1),.nRD(nrd),.nWR(nwr),.din(din),.dout(cdout),.img_mounted(mounted),.img_wp(1'b0),.img_size(32'd8192),.sd_rd(crd),.sd_wr(cwr),.sd_lba(clba),.sd_ack(ack),.sd_buff_addr(baddr),.sd_buff_dout(bdata),.sd_buff_din(csdin),.sd_buff_wr(bwr));
 byte unsigned media[2][8192];
 integer requests=0,writebacks=0,readbytes=0,writtenbytes=0,commands=0,checks=0,loads=0;
 bit host_busy=0,monitor=0,predicate_owned=0;
 reg[7:0] results[7];
 task automatic step;@(posedge clk);#2;endtask
 task automatic cycles(input integer n);repeat(n)step();endtask
 function automatic[7:0] pattern(input integer drive,version,index);
  return 8'(drive*31+version*53+index*17);
 endfunction
 initial forever begin: host
  integer drive,block;bit writing;
  wait(|rd || |wr);host_busy=1;cycles(3);
  if({wr,rd}!=4'b0001 && {wr,rd}!=4'b0010 && {wr,rd}!=4'b0100 && {wr,rd}!=4'b1000)$fatal(1,"Nonexclusive host request");
  drive=(rd[1]||wr[1])?1:0;block=int'(lba);writing=|wr;
  if(block>=16)$fatal(1,"Host LBA out of fixture range");
  requests++;if(writing)writebacks++;
  @(negedge clk);ack=1;
  for(integer a=0;a<512;a++)begin
   @(negedge clk);baddr=9'(a);bdata=media[drive][block*512+a];bwr=!writing;step();
   if(writing)begin
    if(sdin!==csdin)$fatal(1,"Writeback payload differs");
    media[drive][block*512+a]=sdin;
   end
  end
  @(negedge clk);bwr=0;ack=0;cycles(20);host_busy=0;
 end
 always @(posedge clk)begin
  if(monitor && !reset && ce && dut.state==dut.COMMAND_RW_DATA_EXEC4 &&
     candidate.state==candidate.COMMAND_RW_DATA_EXEC4)begin predicate_owned=1;loads++;end
  #3;
  if(monitor)begin
   if({dut.state,dut.hds,dut.ds0,rd,wr,lba,dout,dut.buff_addr,dut.buff_wait,dut.buff_wr} !==
      {candidate.state,candidate.hds,candidate.ds0,crd,cwr,clba,cdout,candidate.buff_addr,candidate.buff_wait,candidate.buff_wr})
    $fatal(1,"Native golden mismatch state=%0d command=%0d",dut.state,commands);
   if(dut.fdc_test.i_bytes_to_read!==candidate.fdc_test.i_bytes_to_read ||
      dut.fdc_test.i_sector_size!==candidate.fdc_test.i_sector_size ||
      dut.fdc_test.i_seek_pos!==candidate.fdc_test.i_seek_pos ||
      dut.fdc_test.i_timeout!==candidate.fdc_test.i_timeout)
    $fatal(1,"Native transfer state mismatch");
   if(predicate_owned && candidate.fdc_test.i_bytes_done !== (candidate.fdc_test.i_bytes_to_read==0))
    $fatal(1,"Native byte predicate mismatch");
   if(predicate_owned && (candidate.fdc_test.i_sector_live !== (candidate.fdc_test.i_sector_size!=0) ||
       candidate.fdc_test.i_timeout_done !== (candidate.fdc_test.i_timeout==0) ||
       candidate.fdc_test.i_bytes_three !== (17'({candidate.fdc_test.i_bytes_to_read,1'b0})+17'(candidate.fdc_test.i_bytes_to_read))))
    $fatal(1,"Native derived state mismatch");
   checks++;
  end
 end
 task automatic make_media(input integer drive,size_code,versions,input bit extended);
  integer bytes,stored,track_units,fixture_file;string signature;
  bytes=128<<size_code;stored=bytes*versions;track_units=(256+stored+255)/256;
  for(integer i=0;i<8192;i++)media[drive][i]=0;
  signature=extended?"EXTENDED CPC DSK File\r\nDisk-Info\r\n":"MV - CPCEMU Disk-File\r\nDisk-Info\r\n";
  for(integer i=0;i<signature.len();i++)media[drive][i]=signature.getc(i);
  media[drive][48]=1;media[drive][49]=1;media[drive][50]=0;media[drive][51]=8'(track_units);media[drive][52]=8'(track_units);
  signature="Track-Info\r\n";
  for(integer i=0;i<signature.len();i++)media[drive][256+i]=signature.getc(i);
  media[drive][256+20]=8'(size_code);media[drive][256+21]=1;
  media[drive][256+24]=0;media[drive][256+25]=0;media[drive][256+26]=1;media[drive][256+27]=8'(size_code);
  media[drive][256+30]=8'(stored);media[drive][256+31]=8'(stored>>8);
  for(integer i=0;i<stored;i++)media[drive][512+i]=pattern(drive,i/bytes,i%bytes);
  if(protected_mode)begin
   media[drive][256+21]=2;
   media[drive][256+32]=0;media[drive][256+33]=0;media[drive][256+34]=2;media[drive][256+35]=0;
   media[drive][256+36]=8'h20;media[drive][256+37]=8'h20;
   media[drive][256+38]=8'h80;media[drive][256+39]=0;
   for(integer i=0;i<128;i++)media[drive][640+i]=pattern(drive,4,i);
  end
  fixture_file=$fopen($sformatf("media-d%0d-n%0d-v%0d-e%0d.hex",drive,size_code,versions,extended),"w");
  if(!fixture_file)$fatal(1,"Cannot preserve generated fixture");
  for(integer i=0;i<8192;i++)$fwrite(fixture_file,"%02x\n",media[drive][i]);
  $fclose(fixture_file);
 endtask
 task automatic mount_drive(input integer drive);
  wait(!host_busy && rd==0 && wr==0);@(negedge clk);mounted=2'(1<<drive);cycles(4);
  @(negedge clk);mounted=0;cycles(4);
  begin: ready_wait
   integer count=0;
   while(!dut.fdc_test.image_ready[drive] || dut.fdc_test.image_scan_state[drive]!=0 || host_busy)begin
    step();count++;if(count>20000)$fatal(1,"Native mount deadline");
   end
  end
 endtask
 task automatic write_port(input[7:0] value);
  @(negedge clk);nrd=1;nwr=1;cycles(4);@(negedge clk);din=value;nwr=0;cycles(4);
  @(negedge clk);nwr=1;cycles(4);
 endtask
 task automatic read_port(output reg[7:0] value);
  @(negedge clk);nrd=1;nwr=1;cycles(4);@(negedge clk);nrd=0;cycles(4);value=dout;
  @(negedge clk);nrd=1;cycles(4);
 endtask
 task automatic command(input integer drive,size_code,dtl,input bit writing);
  $display("COMMAND drive=%0d n=%0d dtl=%0d write=%b time=%0t",drive,size_code,dtl,writing,$time);
  write_port(writing?8'h05:8'h06);write_port(8'(drive));write_port(0);write_port(0);
  write_port(protected_mode?2:1);write_port(8'(size_code));write_port(protected_mode?2:1);write_port(0);write_port(8'(dtl));commands++;
 endtask
 task automatic await_data;
  integer count=0;
  while(!(dut.state==dut.COMMAND_RW_DATA_EXEC6 && !dut.sd_busy && !dut.buff_wait && dut.m_status[7]))begin
   step();count++;if(count>20000 || dut.state==dut.COMMAND_READ_RESULTS)$fatal(1,"Native data deadline state=%0d cmd=%0d count=%0d sd_busy=%b buff_wait=%b status=%h rd=%b wr=%b host=%b ack=%b",dut.state,commands,dut.fdc_test.i_bytes_to_read,dut.sd_busy,dut.buff_wait,dut.m_status,rd,wr,host_busy,ack);
  end
 endtask
 task automatic drain_results(input bit timeout_expected);
  integer count=0;reg[7:0] value;
  while(dut.state!=dut.COMMAND_READ_RESULTS)begin step();count++;if(count>20000)$fatal(1,"Results deadline");end
  cycles(4);
  for(integer i=0;i<7;i++)begin read_port(value);results[i]=value;end
  if(dut.state!=dut.COMMAND_IDLE)$fatal(1,"Result drain incomplete");
  if(results[1]!=(timeout_expected?8'h10:(protected_mode?8'h20:8'h80)))$fatal(1,"Unexpected ST1 %h",results[1]);
 endtask
 task automatic read_sector(input integer drive,size_code,dtl,version,input bit after_write);
  integer bytes;reg[7:0] value,expected;
  bytes=size_code?(128<<size_code):dtl;command(drive,size_code,dtl,0);
  for(integer i=0;i<bytes;i++)begin
   await_data();expected=after_write?8'(i*29+7):pattern(drive,version,i);
   if(protected_mode)begin
    expected=pattern(drive,4,i);
    if(SPEEDLOCK_PARAM && i>=bytes-15)expected=8'(expected<<version);
   end
   read_port(value);if(value!==expected)$fatal(1,"Read oracle mismatch byte=%0d actual=%h expected=%h",i,value,expected);
   readbytes++;
  end
  drain_results(0);
 endtask
 task automatic write_sector(input integer drive,size_code,dtl);
  integer bytes;bytes=size_code?(128<<size_code):dtl;command(drive,size_code,dtl,1);
  for(integer i=0;i<bytes;i++)begin await_data();write_port(8'(i*29+7));writtenbytes++;end
  drain_results(0);wait(!host_busy);
  for(integer i=0;i<bytes;i++)if(media[drive][512+i]!==8'(i*29+7))$fatal(1,"Media writeback oracle mismatch byte=%0d",i);
 endtask
 initial begin
  for(integer a=0;a<1024;a++)begin dut.image_track_offsets[a]=16'h5a5a;candidate.image_track_offsets[a]=16'h5a5a;end
  make_media(0,0,1,0);make_media(1,0,1,0);
  cycles(12);@(negedge clk);reset=0;monitor=1;cycles(4);
  for(integer drive=0;drive<2;drive++)begin
   make_media(drive,0,1,0);mount_drive(drive);
   read_sector(drive,0,128,0,0);write_sector(drive,0,128);read_sector(drive,0,128,0,1);
   make_media(drive,3,1,0);mount_drive(drive);
   read_sector(drive,3,0,0,0);write_sector(drive,3,0);read_sector(drive,3,0,0,1);
   make_media(drive,0,3,1);mount_drive(drive);
   for(integer v=0;v<4;v++)read_sector(drive,0,128,v%3,0);
   command(drive,0,128,0);await_data();cycles(CYCLE_PARAM*20+200);drain_results(1);
   command(drive,0,0,0);drain_results(0);
   // Reset while an actual data command owns an outstanding SD read; host drains.
   command(drive,0,128,0);wait(|rd);cycles(12);@(negedge clk);reset=1;cycles(8);
   @(negedge clk);reset=0;wait(!host_busy);mount_drive(drive);read_sector(drive,0,128,0,0);
  end
  if(PROTECTED_PROFILE)begin
   protected_mode=1;make_media(0,0,1,1);mount_drive(0);
   for(integer pass=1;pass<=3;pass++)begin
    read_sector(0,0,128,pass,0);
    if(!results[0][6] || results[2]!=8'h20)$fatal(1,"Protected result status oracle mismatch");
   end
   $display("PROTECTED sector2/status20 last15-byte fuzz shifts1/2/3 PASS");
  end
  if(loads<20 || writebacks<4 || checks<10000)$fatal(1,"Native coverage missing");
  $display("PASS native FDC commands=%0d loads=%0d requests=%0d writebacks=%0d readbytes=%0d writebytes=%0d checks=%0d; bothdrives/standard/extended/weak/LBA/timeout/reset/remount",commands,loads,requests,writebacks,readbytes,writtenbytes,checks);$finish;
 end
 initial begin cycles(1000000);$fatal(1,"Native fixture whole-run deadline");end
endmodule
