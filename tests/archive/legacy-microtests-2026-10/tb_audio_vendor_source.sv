`timescale 1ns/1ps
// Real Intel dcfifo and real mixer/control/I2S; filter arithmetic replaced only
// for this isolated sample transport test. Actual filter composition is separate.
module mf_audio_pll(input refclk,rst,output reg outclk_0=0,outclk_1=0,output reg locked=0);
 reg run=1;
 always #41 if(run)outclk_0=~outclk_0;
 always #164 if(run)outclk_1=~outclk_1;
 always @(posedge refclk or posedge rst) if(rst)locked<=0;else locked<=1;
endmodule

module audio_filters(input clk,reset,input [4:0] att,input [1:0] mix,input is_signed,
 input [31:0] flt_rate,input [39:0] cx,input [7:0] cx0,cx1,cx2,input [23:0] cy0,cy1,cy2,
 input [15:0] core_l,core_r,output [15:0] audio_l,audio_r);
 assign audio_l=reset?0:core_l;assign audio_r=reset?0:core_r;
endmodule
module tb_audio_vendor_source;
 reg refclk=0,control=0,sample=0,reset=1;
 always #7 refclk=~refclk;
 always #35 control=~control;
 always #9 sample=~sample;
 reg [15:0] left=0,right=0;wire mclk,lrck,dac;
 audio_mixer dut(.clk_74b(refclk),.clk_audio(sample),.control_clk(control),.reset(reset),
 .vol_att(4'd0),.mix(2'd0),.is_signed(1'b1),.core_l(left),.core_r(right),.audio_mclk(mclk),.audio_lrck(lrck),.audio_dac(dac));
 reg [31:0] expected[0:1023];integer sent=0,got=0,i,blocked=0;
 always @(posedge sample)if(dut.sample_reset_n && dut.sample_changed) begin
  if(dut.sample_ready)begin expected[sent]=dut.current_sample;sent=sent+1;end
  else blocked=blocked+1;
 end
 always @(negedge mclk)if(dut.sync_fifo.write_en_s)begin
  if(got>=sent || dut.sync_fifo.data_s!==expected[got])$fatal(1,"Accepted sample lost/reordered %0d/%0d got %h wanted %h",got,sent,dut.sync_fifo.data_s,expected[got]);
  got=got+1;
 end
 initial begin
  #1;reset=0;#13;reset=1;#53;reset=0;
  repeat(30)@(negedge sample);
  // Burst exceeds four-entry FIFO capacity; only accepted samples are queued.
  for(i=1;i<100;i=i+1)begin @(negedge sample);left=i;right=~i;end
  @(negedge sample);left=16'hcaf0;right=16'h1234;
  repeat(400)@(negedge mclk);
  if(got!=sent || dut.sync_fifo.data_s!==32'hcaf01234 || blocked==0)$fatal(1,"Latest stationary sample was not retried after full");
  // Flush an occupied old epoch then require first stable nonzero new sample.
  @(negedge mclk);dut.audio_pll.run=0;
  for(i=0;i<12;i=i+1)begin @(negedge sample);left=i;right=i;end
  reset=1;#1;sent=0;got=0;left=16'hbeef;right=16'h7654;
  #100;reset=0;dut.audio_pll.run=1;
  repeat(150)@(negedge mclk);
  if(got!=sent || dut.sync_fifo.data_s!==32'hbeef7654)$fatal(1,"Old epoch survived or first sample lost");
  $display("PASS real Intel FIFO/mixer source backpressure/latest retry/order/occupied reset; blocked=%0d",blocked);$finish;
 end
 initial begin #500000;$fatal(1,"timeout");end
endmodule
