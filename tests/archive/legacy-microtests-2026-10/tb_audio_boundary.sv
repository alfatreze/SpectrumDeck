`timescale 1ns/1ps
// Ideal-clock/lock and FIFO models; not vendor PLL/FIFO qualification.
module mf_audio_pll(input refclk,rst,output reg outclk_0=0,outclk_1=0,output reg locked=0);
 reg run=1;
 always #41 if(run)outclk_0=~outclk_0;
 always #164 if(run)outclk_1=~outclk_1;
 always @(posedge refclk or posedge rst) if(rst)locked<=0;else locked<=1;
endmodule
module dcfifo #(parameter intended_device_family="",lpm_numwords=4,lpm_showahead="OFF",lpm_type="dcfifo",lpm_width=32,lpm_widthu=2,overflow_checking="ON",rdsync_delaypipe=5,underflow_checking="ON",use_eab="ON",wrsync_delaypipe=5,read_aclr_synch="ON",write_aclr_synch="ON")
(input [lpm_width-1:0] data,input rdclk,rdreq,wrclk,wrreq,aclr,output reg [lpm_width-1:0] q,output rdempty,output eccstatus,rdfull,output [lpm_widthu-1:0] rdusedw,output wrempty,wrfull,output [lpm_widthu-1:0] wrusedw);
 reg [lpm_width-1:0] mem[0:1023];integer w=0,r=0;
 assign rdempty=(r==w);assign wrfull=0;assign rdfull=0;assign eccstatus=0;
 assign rdusedw=w-r;assign wrusedw=w-r;assign wrempty=rdempty;
 always @(posedge wrclk or posedge aclr)if(aclr)w<=0;else if(wrreq)begin mem[w%1024]<=data;w<=w+1;end
 always @(posedge rdclk or posedge aclr)if(aclr)begin r<=0;q<=0;end else if(rdreq&&!rdempty)begin q<=mem[r%1024];r<=r+1;end
endmodule
module tb_audio_boundary;
 reg refclk=0,src=0,sample=0,reset=1;
 always #7 refclk=~refclk;
 always #13 src=~src;
 always #5 sample=~sample;
 reg [6:0] controls=7'h65;
 reg [15:0] left=16'h1234,right=16'h5678;
 wire mclk,lrck,dac;
 audio_mixer dut(.clk_74b(refclk),.clk_audio(sample),.control_clk(src),.reset(reset),
 .vol_att(controls[5:2]),.mix(controls[1:0]),.is_signed(controls[6]),.core_l(left),.core_r(right),.audio_mclk(mclk),.audio_lrck(lrck),.audio_dac(dac));
 task settle_controls(input [6:0] wanted);
 integer n;begin : waiting
  for(n=0;n<150;n=n+1)begin @(negedge mclk);if(dut.controls_valid && dut.audio_controls===wanted)disable waiting;end
  $fatal(1,"Mixer controls failed");end
 endtask
 integer k,base_write;
 initial begin
  #31;reset=0;settle_controls(controls);
  // Actual filter receives only the complete destination snapshot.
  for(k=0;k<16;k=k+1)begin @(negedge src);controls=k*7;settle_controls(controls);
   if({dut.audio_filters.is_signed,dut.audio_filters.att[3:0],dut.audio_filters.mix}!==controls)$fatal(1,"Raw control bypass");end
  // Two adjacent one-cycle samples must retain order despite registered write_en.
  @(negedge sample);base_write=dut.sync_fifo.dcfifo_component.w;
  left=16'h1111;right=16'haaaa;
  @(negedge sample);left=16'h2222;right=16'hbbbb;
  repeat(3)@(negedge sample);
  if(dut.sync_fifo.dcfifo_component.mem[base_write%1024]!==32'h1111aaaa ||
     dut.sync_fifo.dcfifo_component.mem[(base_write+1)%1024]!==32'h2222bbbb)
    $fatal(1,"Sample/write-enable alignment failed");
  // PLL loss while clocks are stopped must clear both mailbox and serial output.
  @(negedge mclk);dut.audio_pll.run=0;force dut.audio_pll.locked=0;#3;
  if(dut.controls_valid!==0 || dut.audio_reset_n!==0 || lrck!==0 || dac!==0 || dut.sync_fifo.data_s!==0)$fatal(1,"Lock-loss reset failed");
  controls=7'h7e;left=16'h2468;right=16'h1357;#1000;
  release dut.audio_pll.locked;dut.audio_pll.run=1;settle_controls(controls);
  repeat(40)@(negedge mclk);
  if(dut.sync_fifo.data_s!=={left,right})$fatal(1,"First stationary sample lost after reset: %h",dut.sync_fifo.data_s);
  #3;reset=1;#2;
  if(lrck!==0 || dac!==0 || dut.controls_valid!==0)$fatal(1,"Host reset failed");
  #51;reset=0;settle_controls(controls);
  $display("PASS audio mixer real filter/control/FIFO-wrapper/I2S reset composition; ideal PLL/FIFO models");$finish;
 end
 initial begin #500000;$fatal(1,"timeout");end
endmodule
