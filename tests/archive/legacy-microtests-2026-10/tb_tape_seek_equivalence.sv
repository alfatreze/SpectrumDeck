// SPDX-License-Identifier: MIT
module tb_tape_seek_equivalence;
 reg clk_sys=0;always #5 clk_sys=~clk_sys;
 reg ce=0,mode48k=0,turbo=0,byte_wait=1,pause=0,prev=0,next=0,tape_ready=0,stdload=0,req_hdr=0,rd_en=0;
 reg [1:0] tape_mode=0;reg [24:0] tape_size=1000;reg [7:0] din=0;
 wire [1:0] byte_ready,active,available,audio_out,rd;
 wire [7:0] dout[2];wire [24:0] addr[2];
 tape current(.clk_sys(clk_sys),.ce(ce),.mode48k(mode48k),.turbo(turbo),.byte_wait(byte_wait),.byte_ready(byte_ready[0]),.dout(dout[0]),.pause(pause),.prev(prev),.next(next),.active(active[0]),.available(available[0]),.tape_ready(tape_ready),.tape_mode(tape_mode),.tape_size(tape_size),.stdload(stdload),.req_hdr(req_hdr),.audio_out(audio_out[0]),.rd_en(rd_en),.rd(rd[0]),.addr(addr[0]),.din(din));
 tape_original original(.clk_sys(clk_sys),.ce(ce),.mode48k(mode48k),.turbo(turbo),.byte_wait(byte_wait),.byte_ready(byte_ready[1]),.dout(dout[1]),.pause(pause),.prev(prev),.next(next),.active(active[1]),.available(available[1]),.tape_ready(tape_ready),.tape_mode(tape_mode),.tape_size(tape_size),.stdload(stdload),.req_hdr(req_hdr),.audio_out(audio_out[1]),.rd_en(rd_en),.rd(rd[1]),.addr(addr[1]),.din(din));
 initial begin
  for(integer i=0;i<10000;i++)begin
   @(negedge clk_sys);
   ce=(i%2==0);rd_en=(i%7<3);din=8'(i*13);byte_wait=(i%5!=0);
   tape_ready=(i%2500>4);tape_mode=2'((i/2500)%2);stdload=1;
   pause=(i%300==10);next=(i%499==12);
   @(posedge clk_sys);#1;
   if({byte_ready[0],dout[0],active[0],available[0],audio_out[0],rd[0],addr[0]} !== {byte_ready[1],dout[1],active[1],available[1],audio_out[1],rd[1],addr[1]})$fatal(1,"Non-navigation TAP/CSW divergence at %0d",i);
  end
  $display("PASS 10000 non-navigation TAP/CSW equivalence edges against pinned original RTL");$finish;
 end
endmodule
