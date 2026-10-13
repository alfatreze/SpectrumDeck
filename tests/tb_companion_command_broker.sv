`timescale 1ns/1ps
module tb_companion_command_broker;
 reg clk=0;always #5 clk=~clk;
 reg reset_n=0,lo=0,lb=0,co=0,receipt=0,done=0,drained=0;
 reg [197:0] lp=0,cp=0;wire lg,cg,reject,strobe,busy,owner,accepted,exhausted;
 wire [197:0] packet;wire [31:0] ticket,reserved;
 companion_command_broker #(.BUFFER_BASE(32'h60000000)) dut(clk,reset_n,lo,lb,lp,co,cp,lg,cg,reject,strobe,packet,receipt,done,drained,busy,owner,accepted,ticket,exhausted,reserved);
 integer i,comp_grants=0,legacy_grants=0;
 always @(posedge clk)if(reset_n)begin if(cg)comp_grants<=comp_grants+1;if(lg)legacy_grants<=legacy_grants+1;end
 task complete_current;
 begin
  wait(strobe);@(negedge clk);receipt=1;wait(accepted);@(negedge clk);receipt=0;
  repeat(3)@(negedge clk);if(!busy || strobe)$fatal(1,"lost ownership or duplicate strobe");
  done=1;@(negedge clk);done=0;repeat(3)@(negedge clk);
  if(!busy)$fatal(1,"completion falsely became drained");
  drained=1;@(negedge clk);drained=0;repeat(2)@(negedge clk);if(busy)$fatal(1,"not released");
 end endtask
 initial begin
 repeat(3)@(negedge clk);reset_n=1;cp[133:102]=32'h60000000;cp[69:64]=6'b010000;cp[101:70]=64;lp=198'h12345;
 // Real legacy busy blocks companion admission even without a legacy offer.
 lb=1;co=1;repeat(5)@(negedge clk);if(busy || cg)$fatal(1,"legacy overlap");
 // Simultaneous offers select legacy; packet remains captured despite changes.
 lo=1;@(negedge clk);lo=0;co=0;lb=0;if(!lg || owner || packet!==lp)$fatal(1,"legacy priority");
 lp=0;complete_current();
 for(i=1;i<=24;i=i+1)begin
  @(negedge clk);cp[101:70]=i;receipt=1;done=1;co=1;
  @(negedge clk);co=0;if(!cg || !busy || !owner || reserved!==i)$fatal(1,"no reservation");
  repeat(3)begin @(negedge clk);if(strobe || accepted)$fatal(1,"old receipt accepted");end
  receipt=0;done=0;wait(strobe);cp[101:70]=256;
  if(packet[101:70]!==i)$fatal(1,"uncaptured command parameters");
  complete_current();if(ticket!==i)$fatal(1,"ticket accepted before/after wrong command");
 end
 @(negedge clk);cp[101:70]=0;co=1;@(negedge clk);co=0;
 if(!reject || busy)$fatal(1,"invalid descriptor accepted");
 @(negedge clk);cp[101:70]=64;cp[133:102]=0;co=1;@(negedge clk);co=0;
 if(!reject || busy)$fatal(1,"wrong payload window accepted");cp[133:102]=32'h60000000;
 // Seed only boundary counter to avoid enumerating 2^32 command lifetimes.
 @(negedge clk);dut.ticket_counter=32'hfffffffe;cp[101:70]=64;co=1;
 @(negedge clk);co=0;complete_current();if(!exhausted || ticket!==32'hffffffff)$fatal(1,"ticket boundary");
 @(negedge clk);co=1;@(negedge clk);co=0;if(!reject || busy)$fatal(1,"ticket reused/wrapped");
 @(negedge clk);lo=1;lp=198'h23456;@(negedge clk);lo=0;complete_current();
 if(comp_grants!=25 || legacy_grants!=2)$fatal(1,"grant count");
 $display("PASS broker:legacy exclusion/priority,24 captured commands, stale receipt isolation, completion/drain separation, ticket saturation, invalid descriptor and legacy-after-exhaustion");$finish;
 end
 initial begin #100000;$fatal(1,"timeout");end
endmodule
