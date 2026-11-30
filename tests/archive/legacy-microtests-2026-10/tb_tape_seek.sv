// SPDX-License-Identifier: MIT
module tzxplayer #(parameter TZX_MS=0)(input clk,ce,tzx_ack,restart_tape,input [7:0] host_tap_in,input cass_motor,output tzx_req,loop_start,loop_next,stop,stop48k,cass_read);
 assign {tzx_req,loop_start,loop_next,stop,stop48k,cass_read}=0;
endmodule
module tb_tape_seek;
 reg clk=0; always #5 clk=~clk;
 reg ce=0,ready=0,prev=0,rden=0;reg [1:0] mode=0;
 wire rd;wire [24:0] addr;
 tape dut(.clk_sys(clk),.ce(ce),.mode48k(1'b0),.turbo(1'b0),.byte_wait(1'b1),.pause(1'b0),.prev(prev),.next(1'b0),.tape_ready(ready),.tape_mode(mode),.tape_size(25'd1000),.stdload(1'b0),.req_hdr(1'b0),.rd_en(rden),.rd(rd),.addr(addr),.din(8'hde));
 task edge_step; @(posedge clk);#1;endtask
 task seed(input integer blocknum,st,expected_remaining);
  @(negedge clk);ready=0;ce=0;prev=0;rden=0;mode=0;edge_step();
  @(negedge clk);ready=1;edge_step();
  @(negedge clk);
  dut.playback.blk_num=blocknum;dut.playback.state=st;dut.playback.old_prev=0;
  dut.playback.blk_list[blocknum]=expected_remaining;
  if(blocknum>0)begin
   if(st>3)dut.playback.blk_list[blocknum-1]=expected_remaining+17;
   else begin dut.playback.blk_list[blocknum]=expected_remaining+17;dut.playback.blk_list[blocknum-1]=expected_remaining;end
  end
  dut.size=1000;dut.addr=123;dut.read_cnt=50;dut.read_done=0;dut.rd_req=1;
  dut.playback.tick=5;dut.play_pause=1;
 endtask
 initial begin
  for(integer n=0;n<32;n++)begin
   for(integer branch=0;branch<2;branch++)begin
    seed(n,branch?4:2,600+n);prev=1;ce=1;rden=1;edge_step();
    if(!dut.seek_pending||rd)$fatal(1,"Seek did not suppress read");
    if(dut.seek_index!=((branch||n==0)?n:n-1))$fatal(1,"Index mismatch");
    for(integer stall=0;stall<4;stall++)begin edge_step();if(dut.seek_remaining!=600+n)$fatal(1,"Lookup mismatch");if(!dut.seek_pending||rd||addr!=123)$fatal(1,"Seek changed during refresh window");end
    @(negedge clk);rden=0;ce=0;edge_step();
    if(dut.seek_pending||addr!=400-n||dut.read_cnt!=600+n||dut.rd_req||!dut.read_done)$fatal(1,"Commit mismatch");
    @(negedge clk);ce=1;prev=0;edge_step();
    @(negedge clk);ce=0;edge_step();
    @(negedge clk);rden=1;#1;if(!rd||addr!=400-n)$fatal(1,"First new read not at committed seek");edge_step();
   end
  end
  // An idle refresh window permits commit on the very next system edge.
  // Boundary arithmetic retains the original 25-bit unsigned subtraction.
  for(integer boundary=0;boundary<3;boundary++)begin
   seed(0,2,0);prev=1;ce=1;
   case(boundary)
    0:begin dut.size=0;dut.playback.blk_list[0]=0;end
    1:begin dut.size=25'h1ffffff;dut.playback.blk_list[0]=1;end
    2:begin dut.size=1;dut.playback.blk_list[0]=25'h1ffffff;end
   endcase
   edge_step();if(!dut.seek_pending||rd)$fatal(1,"Idle seek issue failed");
   @(negedge clk);ce=0;edge_step();
   if(!dut.seek_pending||dut.seek_lookup_pending||rd||addr!=123)$fatal(1,"Idle lookup stage failed");
   @(negedge clk);edge_step();
   case(boundary)
    0:if(addr!=0)$fatal(1,"Zero arithmetic failed");
    1:if(addr!=25'h1fffffe)$fatal(1,"Maximum arithmetic failed");
    2:if(addr!=2)$fatal(1,"Wrap arithmetic failed");
   endcase
  end
  seed(3,2,777);prev=1;ce=1;rden=1;edge_step();
  @(negedge clk);ready=0;edge_step();if(dut.seek_pending||rd)$fatal(1,"Unload cancellation failed");
  seed(3,2,777);prev=1;ce=1;rden=1;edge_step();
  @(negedge clk);mode=1;edge_step();if(dut.seek_pending||dut.rd_req)$fatal(1,"Mode cancellation failed");
  $display("PASS 64 indexed + 3 boundary TAP seek cases: lookup, stalled refresh, CE-off commit, first read, unload/mode cancellation");$finish;
 end
endmodule
