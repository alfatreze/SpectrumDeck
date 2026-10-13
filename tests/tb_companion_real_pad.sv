`timescale 1ns/1ps
module tb_companion_real_pad;
 reg bridge_clk=0,cpu_clk=0,cold=0;always #5 bridge_clk=~bridge_clk;always #13 cpu_clk=~cpu_clk;
 tri1 line;reg host_low=0;assign line=host_low?1'b0:1'bz;
 wire [31:0] k1,k2,k3,k4,j1,j2,j3,j4,sampled;wire [15:0] t1,t2,t3,t4;wire timed_out;
 io_pad_controller receiver(.clk(bridge_clk),.reset_n(cold),.pad_1wire(line),
  .cont1_key(k1),.cont2_key(k2),.cont3_key(k3),.cont4_key(k4),.cont1_joy(j1),.cont2_joy(j2),
  .cont3_joy(j3),.cont4_joy(j4),.cont1_trig(t1),.cont2_trig(t2),.cont3_trig(t3),.cont4_trig(t4),.rx_timed_out(timed_out));
 companion_diagnostic_pad crossing(bridge_clk,cold,k1,cpu_clk,cold,sampled);
 // Explicit finite FPGA binary power-up model for free-running counters/queues.
 // No protocol/engine state, controller packet or CDC payload is seeded.
 initial begin receiver.rx_timeout=0;receiver.auto_poll_cnt=0;receiver.heartbeat_cnt=0;
  receiver.auto_poll_queue=0;receiver.heartbeat_queue=0;end
 integer bridge_edges=0,packets=0,heartbeats=0;reg [31:0] words[0:11],request;
 always @(posedge bridge_clk)bridge_edges<=bridge_edges+1;
 always @(posedge cpu_clk)if(cold && sampled!==0 && sampled!==32'h10000020 && sampled!==32'h30000002)
  $fatal(1,"typed PAD snapshot tore");
 task receive_request(output [31:0] value);
  begin value=0;
   for(integer n=0;n<32;n=n+1)begin
    @(negedge line);repeat(30)@(negedge bridge_clk);
    if(line!==0 && line!==1)$fatal(1,"PAD unknown/contended");value={value[30:0],line};
   end
   repeat(80)@(negedge bridge_clk);
  end
 endtask
 task send_word(input [31:0] value);
  begin
   for(integer bitn=31;bitn>=0;bitn=bitn-1)begin
    host_low=1;repeat(20)@(negedge bridge_clk);
    host_low=!value[bitn];repeat(20)@(negedge bridge_clk);
    host_low=0;repeat(20)@(negedge bridge_clk);
   end
   repeat(16)@(negedge bridge_clk);
  end
 endtask
 task poll;
  begin request=0;
   while(request!==32'h4a10000c)begin
    receive_request(request);
    if(request==32'h4afe0000)heartbeats=heartbeats+1;
    else if(request!==32'h4a10000c)$fatal(1,"unexpected PAD poll=%h",request);
   end
   if(bridge_edges<1048576)$fatal(1,"startup delay shortcut");
  end
 endtask
 task check_packet;
  begin repeat(30)@(negedge bridge_clk);repeat(20)@(negedge cpu_clk);
   if({k1,j1,t1,k2,j2,t2,k3,j3,t3,k4,j4,t4}!==
    {words[0],words[1],words[2][15:0],words[3],words[4],words[5][15:0],words[6],words[7],words[8][15:0],words[9],words[10],words[11][15:0]})$fatal(1,"native controller fields");
   if(sampled!==words[0])$fatal(1,"real PAD crossing/type lost");
   if(timed_out)$fatal(1,"valid packet timeout");packets=packets+1;
  end
 endtask
 initial begin
  #50000000;$fatal(1,"PAD timeout");
 end
 initial begin
  repeat(10)@(negedge bridge_clk);cold=1;
  words[0]=32'h10000020;words[1]=32'h12345678;words[2]=32'habcd5678;
  words[3]=32'h20000010;words[4]=32'h89abcdef;words[5]=32'hffff2345;
  words[6]=32'h40000001;words[7]=32'h04050607;words[8]=32'h00005678;
  words[9]=32'h50000002;words[10]=32'h5678abcd;words[11]=32'hffff6789;
  poll;for(integer n=0;n<12;n=n+1)send_word(words[n]);check_packet;
  words[0]=32'h30000002;words[1]=32'hfedcba98;words[2]=32'h123489ab;
  poll;for(integer n=0;n<12;n=n+1)send_word(words[n]);check_packet;
  $display("PASS real PAD FSM: full startup, packets=%0d heartbeat=%0d all4controller fields, full typed key through coherent mailbox, edges=%0d",packets,heartbeats,bridge_edges);$finish;
 end
endmodule
