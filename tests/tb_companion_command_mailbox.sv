`timescale 1ns/1ps
module tb_companion_command_mailbox;
 reg cpu=0,bridge=0;always #71 cpu=~cpu;always #7 bridge=~bridge;
 reg rs=0,rb=0,offer=0,lo=0,lb=0,done=0,drained=0,accept=0;
 reg [197:0] cp=0,lp=0;
 wire lg,cg,reject,strobe,busy,owner,accepted,exhausted,received,idle,bvalid,bowner,ar;
 wire [197:0] packet,bpacket;wire [31:0] ticket,reserved,bticket;
 companion_command_broker #(.BUFFER_BASE(32'h60000000)) broker(cpu,rs,lo,lb,lp,offer,cp,
 lg,cg,reject,strobe,packet,received,done,drained,busy,owner,accepted,ticket,exhausted,reserved);
 companion_command_mailbox crossing(cpu,rs,bridge,rb,strobe,packet,reserved,owner,
 received,idle,bvalid,bpacket,bticket,bowner,accept,ar);
 integer i,accepts=0;reg [197:0] expected;reg [31:0] expected_ticket;
 always @(posedge bridge)if(rb && bvalid && accept && ar)accepts<=accepts+1;
 task run_command(input integer n,input bit legacy);
 begin
  wait(idle && !busy);@(negedge cpu);cp[101:70]=n;expected=legacy?lp:cp;
  expected_ticket=legacy?0:ticket+1;lo=legacy;offer=!legacy;
  @(negedge cpu);lo=0;offer=0;wait(bvalid);
  repeat(5)@(negedge bridge);
  if(bpacket!==expected || bticket!==expected_ticket || bowner!==!legacy || received || accepted)$fatal(1,"incoherent/early acceptance");
  // The downstream cannot acknowledge until actual acceptance; held valid
  // and captured tag survive consumer backpressure and later source changes.
  cp[101:70]=256;@(negedge bridge);accept=1;wait(received);
  repeat(3)@(negedge bridge);accept=0;wait(accepted || !strobe);
  if(!legacy && ticket!==expected_ticket)$fatal(1,"wrong returned receipt ticket");
  @(negedge cpu);done=1;@(negedge cpu);done=0;
  repeat(4)@(negedge cpu);if(!busy)$fatal(1,"completion freed undrained command");
  drained=1;@(negedge cpu);drained=0;wait(idle && !busy);
 end endtask
 initial begin
 repeat(3)@(negedge bridge);rb=1;repeat(2)@(negedge cpu);rs=1;
 cp[69:64]=6'b010000;cp[133:102]=32'h60000000;cp[197:182]=16'h345;lp=198'h12345;
 for(i=1;i<=16;i=i+1)run_command(i,0);
 run_command(64,1);run_command(65,0);
 if(accepts!=18 || ticket!=17)$fatal(1,"duplicate/lost acceptance");
 rb=0;rs=0;repeat(2)@(negedge bridge);rb=1;repeat(5)@(negedge cpu);rs=1;
 repeat(12)@(negedge cpu);if(received || bvalid)$fatal(1,"reset ghost");
 $display("PASS broker/tagged mailbox:18 coherent owner/ticket/descriptor transfers, actual mailbox receipt, held-valid dedup/backpressure, legacy ticket, delayed drain, joint reset/unequal release");$finish;
 end
 initial begin #2000000;$fatal(1,"timeout");end
endmodule
