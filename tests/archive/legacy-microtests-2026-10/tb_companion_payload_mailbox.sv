`timescale 1ns/1ps
module tb_companion_payload_mailbox;
 reg bridge=0,cpu=0;always #7 bridge=~bridge;always #71 cpu=~cpu;
 reg rb=0,rs=0,owned=0,complete=0,take=0,release_valid=0;
 reg [31:0] ticket=0,release_ticket=0;reg [8:0] bytes=0;reg [2:0] error=0;
 wire ready,valid,received,release_req,stale;wire [31:0] result_ticket;wire [8:0] result_bytes;wire [2:0] result_error;
 companion_payload_mailbox dut(bridge,rb,cpu,rs,owned,complete,ticket,bytes,error,ready,valid,take,
 result_ticket,result_bytes,result_error,release_valid,release_ticket,received,release_req,stale);
 integer releases=0,stales=0,i;
 always @(posedge bridge)if(rb)begin if(release_req)releases<=releases+1;if(stale)stales<=stales+1;end
 task send_release(input [31:0] t);
 begin @(negedge cpu);release_ticket=t;release_valid=1;wait(received);
 repeat(4)@(negedge cpu);release_valid=0;repeat(2)@(negedge cpu);end endtask
 initial begin
 repeat(3)@(negedge bridge);rb=1;repeat(2)@(negedge cpu);rs=1;
 for(i=1;i<=24;i=i+1)begin
  wait(ready);@(negedge bridge);ticket=i;bytes=i*7;error=i%8;owned=1;complete=0;
  repeat(5)@(negedge cpu);if(valid)$fatal(1,"completion before capture");
  @(negedge bridge);complete=1;wait(valid);
  repeat(5)@(negedge cpu);
  if(result_ticket!==i || result_bytes!==i*7 || result_error!==(i%8))$fatal(1,"incoherent result");
  @(negedge cpu);take=1;@(negedge cpu);take=0;wait(ready);
  repeat(7)@(negedge cpu);if(valid)$fatal(1,"duplicate completion while owned");
  send_release(i-1);if(stales!=i || releases!=i-1)$fatal(1,"stale release freed current ticket");
  send_release(i);if(releases!=i || stales!=i)$fatal(1,"release duplicated/lost");
  @(negedge bridge);owned=0;complete=0;repeat(3)@(negedge bridge);
 end
 // No owner: stale release is consumed but cannot free a future ticket.
 send_release(25);if(stales!=25 || releases!=24)$fatal(1,"no-owner release");
 // Joint reset, unequal release; no previous status/release may reappear.
 rb=0;rs=0;repeat(2)@(negedge bridge);rb=1;repeat(5)@(negedge cpu);rs=1;
 repeat(12)@(negedge cpu);if(valid || release_req || stale)$fatal(1,"reset ghost");
 $display("PASS payload mailboxes:24 coherent results, held status/take, one result per ownership, stale/no-owner release rejection, held-request dedup, joint reset/unequal release");$finish;
 end
 initial begin #2000000;$fatal(1,"timeout");end
endmodule
