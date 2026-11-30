// SPDX-License-Identifier: MIT
module tb_u765_metadata_scan;
 parameter bit ZERO_TRACK_NEGATIVE=0;
 parameter bit ZERO_TRACK_REJECT=0;
 reg clk=0;always #5 clk=~clk;
 reg ce=0;always @(negedge clk) ce=~ce;
 reg reset=1;reg [1:0] mounted=0;reg nwr=1,nrd=1;reg [7:0] din=0;
 reg ack=0,bwr=0;reg[8:0] baddr=0;reg[7:0] bdata=0;
 wire[1:0] rd,crd;wire[31:0] lba,clba;wire[7:0] dout,cdout;
 integer tracks=2,sides=1;reg extended=0;
 u765 dut(.clk_sys(clk),.ce(ce),.reset(reset),.ready(2'b11),.motor(2'b11),.available(2'b11),.fast(1'b1),.a0(1'b1),.nRD(nrd),.nWR(nwr),.din(din),.dout(dout),.img_mounted(mounted),.img_wp(1'b0),.img_size(32'd100000),.sd_rd(rd),.sd_lba(lba),.sd_ack(ack),.sd_buff_addr(baddr),.sd_buff_dout(bdata),.sd_buff_wr(bwr));
 u765_candidate candidate(.clk_sys(clk),.ce(ce),.reset(reset),.ready(2'b11),.motor(2'b11),.available(2'b11),.fast(1'b1),.a0(1'b1),.nRD(nrd),.nWR(nwr),.din(din),.dout(cdout),.img_mounted(mounted),.img_wp(1'b0),.img_size(32'd100000),.sd_rd(crd),.sd_lba(clba),.sd_ack(ack),.sd_buff_addr(baddr),.sd_buff_dout(bdata),.sd_buff_wr(bwr));
 bit written[1024];integer writes=0,consumes=0,requests=0,checked=0;
 integer response_row=0;reg response_known=0;reg monitor=0;
 task step;@(posedge clk);#2;endtask
 task cycles(input integer n);repeat(n)step();endtask
 function automatic[7:0] payload(input integer a,input bit header);
  payload=0;
  if(header && a<256)begin
   if(a==0)payload=extended?"E":"M";
   if(a==48)payload=8'(tracks);
   if(a==49)payload=8'(sides);
   if(a==51)payload=1;
   if(a>=52 && a<52+tracks*sides)payload=8'(extended?((a&1)?0:1):1);
  end else begin
   if((a&255)==20 || (a&255)==21 || (a&255)==26)payload=1;
  end
 endfunction
 // Real incoming SD writes into actual dual-port buffer; ack is CE synchronized.
 initial forever begin
  wait(|rd);cycles(3);requests++;
  @(negedge clk);ack=1;
  for(integer a=0;a<512;a++)begin
   @(negedge clk);baddr=9'(a);bdata=payload(a,lba==0 && dut.sd_buff_type==dut.UPD765_SD_BUFF_SECTOR);bwr=1;step();
  end
  @(negedge clk);bwr=0;ack=0;cycles(20);
 end
 always @(posedge clk)begin
  if(dut.image_track_offsets_wr)begin
   written[{dut.ds0,dut.image_track_offsets_addr}]=1;writes++;
  end
  if(monitor && !reset && ce && !dut.sd_busy && !dut.buff_wait &&
    ((dut.state==dut.COMMAND_RELOAD_TRACKINFO1 && dut.fdc_test.image_ready[dut.ds0]) || dut.state==dut.COMMAND_READ_ID_EXEC1))begin
   if(!response_known)$fatal(1,"UNWRITTEN_METADATA_CONSUMED row=%0d state=%0d",response_row,dut.state);
   if(candidate.image_track_offset_present!==(dut.image_track_offsets_in!=0))$fatal(1,"Correlated response mismatch");
   consumes++;
  end
  response_row={dut.ds0,dut.image_track_offsets_addr};response_known=written[response_row];
  #2;
  if(monitor && !reset)begin
   if({dut.state,dut.hds,dut.ds0,rd,lba,dout,dut.image_track_offsets_in}!=={candidate.state,candidate.hds,candidate.ds0,crd,clba,cdout,candidate.image_track_offsets_in})$fatal(1,"Controller golden mismatch state=%0d",dut.state);
   checked++;
  end
 end
 task mount_drive(input integer drive);
  @(negedge clk);mounted=2'(1<<drive);cycles(4);
  @(negedge clk);mounted=0;for(integer a=drive*512;a<(drive+1)*512;a++)written[a]=0;
  cycles(4);
 endtask
 task await_ready(input integer drive);
  integer n=0;
  while(!dut.fdc_test.image_ready[drive] || dut.fdc_test.image_scan_state[drive]!=0)begin
   step();n++;if(n>10000)$fatal(1,"Scan deadline drive=%0d state=%0d",drive,dut.fdc_test.image_scan_state[drive]);
  end
 endtask
 task write_port(input[7:0] v);
  @(negedge clk);nwr=1;cycles(4);@(negedge clk);din=v;nwr=0;cycles(4);@(negedge clk);nwr=1;cycles(4);
 endtask
 task read_id(input integer drive,input integer head);
  write_port(8'h0a);write_port(8'((head<<2)|drive));
  begin: waiting
   integer n=0;
   while(dut.state!=dut.COMMAND_READ_RESULTS)begin step();n++;if(n>10000)$fatal(1,"READ_ID deadline state=%0d",dut.state);end
  end
  for(integer i=0;i<7;i++)begin @(negedge clk);nrd=1;cycles(4);@(negedge clk);nrd=0;cycles(4);end
  @(negedge clk);nrd=1;cycles(4);
  if(dut.state!=dut.COMMAND_IDLE)$fatal(1,"Result drain incomplete");
 endtask
 initial begin
  // Deliberately uncorrelated untouched memory: no simulator power-up-zero claim.
  for(integer a=0;a<1024;a++)begin dut.image_track_offsets[a]=16'h5a5a;candidate.image_track_offsets[a]=17'h05a5a;written[a]=0;end
  cycles(12);@(negedge clk);reset=0;monitor=1;cycles(4);
  if(ZERO_TRACK_REJECT)begin
   tracks=0;mount_drive(0);await_ready(0);monitor=0;
   if(candidate.fdc_test.image_ready[0] || candidate.fdc_test.image_scan_state[0]!=0 || writes!=0)$fatal(1,"Zero-track readiness not rejected");
   write_port(8'h0a);write_port(8'h00);
   cycles(20);
   if(candidate.state!=candidate.COMMAND_READ_RESULTS || candidate.fdc_test.status[1]!=8'b101 || candidate.sd_rd!=0)$fatal(1,"Zero-track command did not return not-ready result");
   $display("PASS zero-track image rejected before offset lookup; native READ_ID returns not-ready");$finish;
  end
  if(ZERO_TRACK_NEGATIVE)begin tracks=0;mount_drive(0);await_ready(0);read_id(0,0);$fatal(1,"Missing zero-track counterexample");end
  for(integer drive=0;drive<2;drive++)begin
   sides=1;extended=0;mount_drive(drive);await_ready(drive);read_id(drive,0);
   write_port(8'h0f);write_port(8'(drive));write_port(8'h01);cycles(40);
   if(dut.fdc_test.pcn[drive]!=1 || candidate.fdc_test.pcn[drive]!=1)$fatal(1,"Native SEEK did not reach last cylinder");
   read_id(drive,0);
   sides=2;extended=1;mount_drive(drive);await_ready(drive);read_id(drive,0);read_id(drive,1);
   // Reset during remount restarts actual scanner; transport may still drain.
   mount_drive(drive);cycles(30);@(negedge clk);reset=1;cycles(8);@(negedge clk);reset=0;
   await_ready(drive);read_id(drive,0);
  end
  if(consumes<8 || writes<16 || requests<6)$fatal(1,"Missing acquisition/consumer coverage");
  $display("PASS actual scan golden writes=%0d consumes=%0d requests=%0d checked=%0d bothdrives/remount/reset",writes,consumes,requests,checked);$finish;
 end
 initial begin cycles(100000);$fatal(1,"Whole scan deadline");end
endmodule
