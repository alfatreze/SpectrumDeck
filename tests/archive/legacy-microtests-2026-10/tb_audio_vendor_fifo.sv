`timescale 1ns/1ps
module tb_audio_vendor_fifo;
 reg wclk=0,rclk=0,run_w=1,run_r=1,reset=1,we=0;
 reg [31:0] data=0;
 always #9 if(run_w) wclk=~wclk;
 always #41 if(run_r) rclk=~rclk;
 wire [31:0] observed;wire pulse;
 sync_fifo #(.WIDTH(32)) dut(.reset(reset),.clk_write(wclk),.clk_read(rclk),.write_en(we),.data(data),.data_s(observed),.write_en_s(pulse));
 reg [31:0] expected[0:255];integer submitted=0,received=0,i;
 always @(negedge rclk) if(!reset && pulse) begin
  if(received>=submitted)$fatal(1,"Duplicate or unowned FIFO publication");
  if(observed!==expected[received])$fatal(1,"FIFO ordering got %h expected %h index %0d",observed,expected[received],received);
  received=received+1;
 end
 task push(input [31:0] v);
 begin @(negedge wclk);data=v;we=1;expected[submitted]=v;submitted=submitted+1;
 @(negedge wclk);we=0;end
 endtask
 task drain;
 integer j;begin : wait_drain
 for(j=0;j<300;j=j+1)begin @(negedge rclk);#1;if(received==submitted)disable wait_drain;end
 $fatal(1,"FIFO failed to drain: %0d/%0d",received,submitted);end
 endtask
 initial begin
  #3;reset=0;#13;reset=1;#61;reset=0;
  repeat(12)@(negedge wclk);
  for(i=0;i<16;i=i+1)begin push(32'h12340000+i);drain;end
  // Four resident entries exercise the real depth-four standard-latency model.
  @(negedge rclk);run_r=0;
  for(i=0;i<4;i=i+1)push(32'hfedc0000+i);
  run_r=1;drain;
  // Reset with queued old data while both clocks are stopped, then new epoch.
  @(negedge rclk);run_r=0;push(32'hbad0bad0);
  @(negedge wclk);run_w=0;
  #5;reset=1;#1;if(observed!==0||pulse!==0)$fatal(1,"Asynchronous reset failed");
  submitted=0;received=0;#37;reset=0;#200;
  if(observed!==0||pulse!==0)$fatal(1,"Reset released without clock");
  run_w=1;run_r=1;repeat(12)@(negedge wclk);push(32'h76543210);drain;
  repeat(40)@(negedge rclk);
  $display("PASS installed Intel dcfifo ordering/reset:16singles/4resident/queuedreset/new epoch");$finish;
 end
 initial begin #500000;$fatal(1,"timeout");end
endmodule
