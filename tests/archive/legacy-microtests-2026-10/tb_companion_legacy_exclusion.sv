// Admission-only proof around the extracted production loader; not a full APF composition.
module tb_companion_legacy_exclusion;
 reg clk=0;always #5 clk=~clk;
 reg reset_n=0,request=0,stall=0,cpu_ack=0,receipt=0,host_ack=0,done=0,offer=0;
 wire strobe,wr,complete,download;wire [31:0] addr,length,offset;
 wire [15:0] offset_high;wire [2:0] error;wire [4:0] state;wire [7:0] data;
 ioctl_under_test loader(clk,reset_n,request,32'd1025,48'h123400000100,
  stall,cpu_ack,receipt,host_ack,done,3'b0,strobe,wr,complete,download,
  addr,length,offset,offset_high,error,state,data);
 // Conservative candidate admission contract, NOT wired into production.
 // The pending request closes the idle-state same-edge race.
 wire lifetime=request || state!=0 || download || complete;
`ifdef EARLY_RELEASE
 wire legacy_busy=strobe;
`else
 wire legacy_busy=lifetime;
`endif
 wire grant,rejected,busy,owner,accepted,command_strobe,exhausted,legacy_grant;
 wire [197:0] command;wire [31:0] ticket,reserved;
 wire [197:0] packet={16'h345,32'b0,16'b0,32'h60000000,32'd64,6'b010000,64'b0};
 companion_command_broker #(.BUFFER_BASE(32'h60000000)) broker(
  clk,reset_n,1'b0,legacy_busy,198'b0,offer,packet,legacy_grant,grant,rejected,
  command_strobe,command,1'b0,1'b0,1'b0,busy,owner,accepted,ticket,exhausted,reserved);
 integer commands=0,held_cycles=0;
 always @(negedge clk)if(reset_n)begin
  if(lifetime && (grant || busy || command_strobe))$fatal(1,"companion admitted during legacy lifetime");
  if(lifetime && offer)held_cycles=held_cycles+1;
 end
 task host_block(input integer expected);
 begin
  wait(state==2);@(negedge clk);
  if(length!==expected || offset_high!==16'h1234)$fatal(1,"legacy descriptor changed");
  commands=commands+1;receipt=1;
  wait(state==3);@(negedge clk);receipt=0;host_ack=1;
  wait(state==4);@(negedge clk);host_ack=0;done=1;
  wait(state==5);@(negedge clk);done=0;
 end endtask
 initial begin
  repeat(3)@(negedge clk);reset_n=1;request=1;
  host_block(1024);
  wait(state==6);@(negedge clk);request=0;offer=1;stall=1;
  repeat(9)@(negedge clk);
  if(state!=6)$fatal(1,"loader did not retain stalled consumption");
  stall=0;
  host_block(1);
  wait(state==10);@(negedge clk);
  if(!complete || download || addr!=1025 || error)$fatal(1,"legacy completion mismatch");
  repeat(11)@(negedge clk);
  if(state!=10)$fatal(1,"firmware acknowledgement did not retain ownership");
  cpu_ack=1;wait(state==0);@(negedge clk);cpu_ack=0;
  wait(grant);@(negedge clk);
  if(commands!=2 || held_cycles<1000 || !owner)$fatal(1,"coverage missing");
  $display("PASS actual legacy exclusion: 1024+1 bytes, stalled consumption, inter-block gap, completion awaiting firmware ACK, companion admitted only afterward; held=%0d",held_cycles);
  $finish;
 end
 initial begin #300000;$fatal(1,"timeout");end
endmodule
