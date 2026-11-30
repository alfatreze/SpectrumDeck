`timescale 1ns/1ps
module tb_native_pad_serial;
 reg clk=0,supervisor=0,reset_n=0;
 always #7 clk=~clk;
 always #71 supervisor=~supervisor;
 tri1 pad;
 reg host_low=0;
 assign pad=host_low?1'b0:1'bz;
 wire [31:0] key[0:3],joy[0:3];wire [15:0] trig[0:3];wire timeout;
 io_pad_controller dut(.clk(clk),.reset_n(reset_n),.pad_1wire(pad),
  .cont1_key(key[0]),.cont2_key(key[1]),.cont3_key(key[2]),.cont4_key(key[3]),
  .cont1_joy(joy[0]),.cont2_joy(joy[1]),.cont3_joy(joy[2]),.cont4_joy(joy[3]),
  .cont1_trig(trig[0]),.cont2_trig(trig[1]),.cont3_trig(trig[2]),.cont4_trig(trig[3]),.rx_timed_out(timeout));
 wire [31:0] sampled;
 companion_diagnostic_pad crossing(clk,reset_n,key[0],supervisor,reset_n,sampled);
 // Explicit model assumption, not receiver acquisition/state seeding:
 // only the three free-running counters start at zero, as a digital FPGA
 // power-up model. No protocol state, received word or synchronizer is seeded.
 initial begin dut.rx_timeout=0;dut.auto_poll_cnt=0;dut.heartbeat_cnt=0;end
 integer commands=0,frames=0,timeouts=0,checks=0;
 always @(posedge timeout)timeouts=timeouts+1;
 task receive_command(output reg[31:0] word);
  begin
   word=0;
   for(integer b=31;b>=0;b=b-1)begin
    @(negedge pad);#420;
    if(pad!==1'b0 && pad!==1'b1)$fatal(1,"invalid command pin");
    word[b]=pad;
   end
   repeat(50)@(negedge clk);
   commands=commands+1;
  end
 endtask
 task wait_poll;
  reg[31:0] command;
  begin
   receive_command(command);
   while(command==32'h4afe0000)receive_command(command);
   if(command!==32'h4a10000c)$fatal(1,"wrong native PAD command %h",command);
  end
 endtask
 function automatic [31:0] response(input integer frame,input integer n);
  if(n%3==0)response=((n/3+1)<<28) | (frame ? 32'h00000020:32'h00000010) | (n<<8);
  else response=32'h01234567 ^ (frame*32'h11111111) ^ (n*32'h01010101);
 endfunction
 task send_word(input [31:0] word);
  begin
   for(integer b=31;b>=0;b=b-1)begin
    host_low=1;repeat(20)@(negedge clk);
    host_low=!word[b];repeat(20)@(negedge clk);
    host_low=0;repeat(20)@(negedge clk);
   end
   repeat(15)@(negedge clk);
  end
 endtask
 task check_frame(input integer frame);
  reg[31:0] expected;
  begin
   for(integer player=0;player<4;player=player+1)begin
    expected=response(frame,player*3);
    if(key[player]!==expected)$fatal(1,"native PAD key/type mismatch player%0d got%h expected%h",player,key[player],expected);
    expected=response(frame,player*3+1);
    if(joy[player]!==expected)$fatal(1,"native PAD joy mismatch");
    expected=response(frame,player*3+2);
    if(trig[player]!==expected[15:0])$fatal(1,"native PAD trigger mismatch");
    checks=checks+3;
   end
   repeat(20)@(negedge supervisor);
   if(sampled!==response(frame,0))$fatal(1,"native PAD typed mailbox mismatch");
   checks=checks+1;frames=frames+1;
  end
 endtask
 initial begin
  repeat(12)@(negedge clk);reset_n=1;
  for(integer frame=0;frame<2;frame=frame+1)begin
   wait_poll();
   for(integer n=0;n<12;n=n+1)send_word(response(frame,n));
   check_frame(frame);
  end
  // Warm reset leaves the published receiver key held; downstream mailbox
  // resets jointly and then republishes that coherent held word.
  reset_n=0;repeat(12)@(negedge clk);
  if(key[0]!==response(1,0))$fatal(1,"unexpected native warm-reset key clearing");
  reset_n=1;repeat(30)@(negedge supervisor);
  if(sampled!==response(1,0))$fatal(1,"held key not republished after warm reset");
  // Withhold the next poll response and observe native timeout recovery.
  wait_poll();
  wait(timeouts>0);
  if(frames!=2 || checks!=26)$fatal(1,"native PAD coverage");
  $display("PASS native PAD pins:frames=%0d checks=%0d commands=%0d timeout=%0d typed32bit CDC/warm-held-key; explicit3counter-zero power-up model",frames,checks,commands,timeouts);
  $finish;
 end
 initial begin #120000000;$fatal(1,"native PAD test timeout");end
endmodule
