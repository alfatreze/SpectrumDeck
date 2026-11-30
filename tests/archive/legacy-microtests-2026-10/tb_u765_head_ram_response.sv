// SPDX-License-Identifier: MIT
module tb_u765_head;
 reg clk=0; always #5 clk=~clk;
 reg ce=0,reset=1,nwr=1;reg [7:0] din=0;
 u765 dut(.clk_sys(clk),.ce(ce),.reset(reset),.ready(2'b11),.motor(2'b11),.available(2'b11),.fast(1'b1),.a0(1'b1),.nRD(1'b1),.nWR(nwr),.din(din),.img_mounted(2'b00),.img_wp(1'b0),.img_size(32'd100000),.sd_ack(1'b0),.sd_buff_addr(9'b0),.sd_buff_dout(8'b0),.sd_buff_wr(1'b0));
 task step;@(posedge clk);#1;endtask
 task pulse;@(negedge clk);ce=0;step();@(negedge clk);ce=1;step();endtask
 reg expected,old_head;integer cases=0;
 initial begin
  repeat(3)step();
  for(integer kind=0;kind<8;kind++)begin
   for(integer initial_head=0;initial_head<2;initial_head++)begin
    @(negedge clk);reset=0;ce=0;nwr=0;din=8'h04;
    dut.ds0=0;dut.hds=1'(initial_head);dut.sd_busy=0;dut.buff_wait=0;
    dut.fdc_test.old_wr=0;dut.fdc_test.image_ready[0]=1;dut.fdc_test.image_sides[0]=1;
    dut.fdc_test.image_trackinfo_dirty[0]=1;dut.fdc_test.old_hds=1;
    dut.fdc_test.i_scan_lock=0;
    case(kind)
     0:begin dut.state=dut.COMMAND_READ_ID1;expected=1;end
     1:begin dut.state=dut.COMMAND_RW_DATA_EXEC8;dut.fdc_test.i_rtrack=1;dut.fdc_test.i_current_sector=0;dut.fdc_test.i_eot=1;dut.fdc_test.i_mt=1;expected=~1'(initial_head);end
     2:begin dut.state=dut.COMMAND_SETUP;dut.fdc_test.i_substate=0;expected=1;end
     3:begin dut.state=dut.COMMAND_SETUP;dut.fdc_test.i_substate=7;dut.fdc_test.image_sides[0]=0;dut.hds=1;expected=0;end
     4:begin dut.state=dut.COMMAND_RELOAD_TRACKINFO;expected=0;end
     5:begin dut.state=dut.COMMAND_RELOAD_TRACKINFO1;expected=1;end
     6:begin dut.state=dut.COMMAND_RELOAD_TRACKINFO4;dut.fdc_test.image_sides[0]=1'(initial_head);expected=1;end
     7:begin dut.state=dut.COMMAND_RELOAD_TRACKINFO4;dut.hds=0;expected=1;end
    endcase
    old_head=dut.hds;step();if(dut.hds!=old_head)$fatal(1,"CE-off head changed kind=%0d",kind);
    @(negedge clk);ce=1;step();if(dut.hds!=expected)$fatal(1,"Head writer mismatch kind=%0d actual=%b expected=%b",kind,dut.hds,expected);
    old_head=dut.hds;
    @(negedge clk);reset=1;ce=1;step();
    if(dut.state!=dut.COMMAND_IDLE || dut.hds!=old_head)$fatal(1,"Reset head/state contract mismatch");
    // Deliberately adjacent first post-reset CE: newly reset IDLE cannot write head.
    @(negedge clk);reset=0;ce=1;step();if(dut.hds!=old_head)$fatal(1,"First post-reset IDLE wrote head");
    cases++;
   end
  end
  // Native two-byte READ_ID command: state is reached through actual port writes.
  for(integer head=0;head<2;head++)begin
   @(negedge clk);reset=1;ce=1;nwr=1;dut.hds=~1'(head);step();
   @(negedge clk);reset=0;dut.fdc_test.image_ready[0]=1;dut.fdc_test.image_sides[0]=1;
   pulse();
   din=8'h0a;nwr=0;pulse();
   if(dut.state!=dut.COMMAND_READ_ID)$fatal(1,"Native READ_ID opcode not consumed");
   pulse();if(dut.state!=dut.COMMAND_READ_ID1)$fatal(1,"Native READ_ID head phase missing");
   nwr=1;pulse();din=8'(head<<2);nwr=0;pulse();
   if(dut.hds!=1'(head) || dut.state!=dut.COMMAND_RELOAD_TRACKINFO)$fatal(1,"Native READ_ID head packet failed");
  end
  // Track-offset response is produced every parent edge, outside functional CE.
  // Seed only metadata/address/state; actual RAM always block supplies response.
  for(integer fresh=0;fresh<2;fresh++)begin
   @(negedge clk);reset=1;ce=0;nwr=1;step();
   @(negedge clk);reset=0;ce=0;
   dut.ds0=0;dut.hds=1;dut.fdc_test.pcn[0]=0;
   dut.state=dut.COMMAND_RELOAD_TRACKINFO;dut.sd_busy=0;dut.buff_wait=0;
   dut.fdc_test.image_ready[0]=1;dut.fdc_test.image_trackinfo_dirty[0]=1;
   dut.fdc_test.i_command=dut.COMMAND_READ_ID2;
   dut.image_track_offsets_addr=9'd12;dut.image_track_offsets_wr=0;
   dut.image_track_offsets[12]=16'(!fresh);dut.image_track_offsets[0]=16'(fresh);step();
   if(dut.image_track_offsets_in!=16'(!fresh))$fatal(1,"RAM preceding response missing");
   // Source reload changes address, clears head and asserts the real buff_wait.
   @(negedge clk);ce=1;step();
   if(dut.image_track_offsets_addr!=0 || dut.hds!=0 || !dut.buff_wait || dut.state!=dut.COMMAND_RELOAD_TRACKINFO1)$fatal(1,"Actual reload address/head/wait staging missing");
   @(negedge clk);ce=0;step();
   if(dut.image_track_offsets_in!=16'(fresh) || dut.hds!=0 || dut.buff_wait)$fatal(1,"RAM actual address-response/CE-off wait contract failed");
   // Immediate next parent edge consumes that response under real CE spacing.
   @(negedge clk);ce=1;
   // STALE_RESPONSE_NEGATIVE_ANCHOR
   step();
   if(fresh==0 && (dut.hds!=1 || dut.state!=dut.COMMAND_READ_ID2))$fatal(1,"RAM fresh zero response was not consumed at next edge");
   if(fresh==1 && (dut.hds!=0 || dut.state!=dut.COMMAND_RELOAD_TRACKINFO2))$fatal(1,"RAM fresh nonzero response was not consumed at next edge");
  end
  $display("RAM response first consumption cases=2 at next parent edge");
  $display("real READ_ID packets=2");
  $display("PASS %0d actual u765 head-write cases, CE-off hold/reset/adjacent first post-reset capture",cases);$finish;
 end
endmodule
