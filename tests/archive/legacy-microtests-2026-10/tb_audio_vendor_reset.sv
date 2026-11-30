`timescale 1ns/1ps
// Actual installed dcfifo model: verify its selected local-clear synchronizers.
module tb_audio_vendor_reset;
 reg wclk=0,rclk=0,run_w=1,run_r=1,reset=0;
 always #9 if(run_w)wclk=~wclk;
 always #41 if(run_r)rclk=~rclk;
 wire [31:0] data;wire pulse,ready;
 sync_fifo #(.WIDTH(32)) dut(.reset(reset),.clk_write(wclk),.clk_read(rclk),.write_en(1'b0),.data(32'd0),.data_s(data),.write_en_s(pulse),.write_ready(ready));
 integer re=0,we=0,checks=0,phase;
 always @(negedge reset)begin re=0;we=0;end
 always @(posedge rclk)begin
  if(reset)re=0;else re=re+1;
  #0.001;
  if(dut.dcfifo_component.DCFIFO_MW.LOWLATENCY.sync_rdaclr !== (reset || re<2))$fatal(1,"Read clear release edge mismatch %0d",re);
  checks=checks+1;
 end
 always @(posedge wclk)begin
  if(reset)we=0;else we=we+1;
  #0.001;
  if(dut.dcfifo_component.DCFIFO_MW.LOWLATENCY.sync_wraclr !== (reset || we<2))$fatal(1,"Write clear release edge mismatch %0d",we);
  checks=checks+1;
 end
 initial begin
  #1;reset=1;#0.002;
  if(dut.dcfifo_component.DCFIFO_MW.use_low_latency_fifo!==1)$fatal(1,"Unexpected vendor FIFO implementation selection");
  if(dut.dcfifo_component.read_aclr_synch!="ON" || dut.dcfifo_component.write_aclr_synch!="ON")$fatal(1,"Clear synchronization disabled");
  for(phase=0;phase<64;phase=phase+1)begin
   reset=1;#0.002;
   if(dut.dcfifo_component.DCFIFO_MW.LOWLATENCY.sync_rdaclr!==1 || dut.dcfifo_component.DCFIFO_MW.LOWLATENCY.sync_wraclr!==1)$fatal(1,"Clear assertion not asynchronous");
   run_w=(phase%4!=1 && phase%4!=3);run_r=(phase%4!=2 && phase%4!=3);
   #(phase*0.137+3);reset=0;#20;
   if(!run_r && dut.dcfifo_component.DCFIFO_MW.LOWLATENCY.sync_rdaclr!==1)$fatal(1,"Read clear released without clock");
   if(!run_w && dut.dcfifo_component.DCFIFO_MW.LOWLATENCY.sync_wraclr!==1)$fatal(1,"Write clear released without clock");
   run_w=1;run_r=1;repeat(6)@(negedge rclk);
  end
  $display("PASS actual vendor selected FIFO clear synchronizers:64phases/stopped read/write/both clocks; %0d edge checks",checks);$finish;
 end
 initial begin #100000;$fatal(1,"timeout");end
endmodule
