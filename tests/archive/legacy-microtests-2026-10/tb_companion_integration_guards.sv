`timescale 1ns/1ps
module tb_companion_integration_guards;
 reg b=0,c=0,g=0;always #7 b=~b;always #31 c=~c;always #5 g=~g;
 reg rst=0,ev=0,take=0;reg [15:0] slot=0;reg [31:0] size=0;
 wire uv,ov;wire [15:0] us;wire [31:0] uz;
 companion_update_event_channel ch(b,rst,ev,slot,size,c,rst,take,uv,us,uz,ov);
 reg selected=1,valid=0,idle=1,hard=0;reg [7:0] addr=0;reg [31:0] data=0;reg [3:0] strb=0;
 wire ready,error,run,gr,fault;wire [31:0] rd;
 companion_guest_launch_bus bus(c,rst,g,selected,valid,addr,data,strb,ready,rd,error,idle,hard,run,gr,fault);
 task event_send(input [15:0] s,input [31:0] z);begin
  @(negedge b);ev=1;slot=s;size=z;@(negedge b);ev=0;end endtask
 task access_bus(input [7:0] a,input [31:0] d,input [3:0] st,input bad);begin
  @(negedge c);valid=1;addr=a;data=d;strb=st;
  @(negedge c);if(!ready || error!==bad)$fatal(1,"bus transaction response %h",a);
  @(negedge c);valid=0;repeat(3)@(negedge c);end endtask
 task expect_read(input [7:0] a,input [31:0] expected);begin
  access_bus(a,0,0,0);if(rd!==expected)$fatal(1,"bus read %h got %h expected %h",a,rd,expected);end endtask
 integer k;
 initial begin
  repeat(4)@(negedge c);rst=1;repeat(4)@(negedge c);
  // One held CDC record plus one pending; third must fault and preserve both.
  event_send(16'h1234,32'hfedcba98);wait(uv);
  event_send(16'h5678,32'habcdef01);event_send(16'h9999,32'h11111111);
  repeat(10)@(negedge c);
  if(!ov || !uv || us!==16'h1234 || uz!==32'hfedcba98)$fatal(1,"overflow replaced held event");
  take=1;@(negedge c);take=0;wait(uv);
  if(us!==16'h5678 || uz!==32'habcdef01)$fatal(1,"overflow replaced pending event");
  take=1;repeat(20)@(negedge c);take=0;
  if(uv || !ov)$fatal(1,"overflow sticky/queue drain");
  if(run || gr)$fatal(1,"guest starts released");
  expect_read(16,1);expect_read(4,0);
  // Held valid assertion has one side effect, including when prepare is rejected later.
  @(negedge c);valid=1;addr=0;data=1;strb=15;repeat(12)@(negedge c);valid=0;
  repeat(4)@(negedge c);expect_read(4,1);if(fault)$fatal(1,"held request repeated");
  access_bus(4,0,15,0);access_bus(8,7,15,0);access_bus(0,4,15,0);access_bus(0,8,15,0);
  if(run || !fault)$fatal(1,"stale epoch admitted");
  access_bus(12,1,15,0);access_bus(4,1,15,0);access_bus(8,3,15,0);
  access_bus(0,4,15,0);access_bus(0,8,15,0);if(run)$fatal(1,"partial evidence admitted");
  access_bus(8,7,15,0);access_bus(0,4,15,0);idle=0;access_bus(0,8,15,0);
  if(run)$fatal(1,"busy guest commit admitted");idle=1;access_bus(0,8,15,0);
  repeat(5)@(negedge g);if(!run || !gr)$fatal(1,"qualified guest commit blocked");
  hard=1;repeat(3)@(negedge c);if(run || gr)$fatal(1,"hard failure failed to hold guest");hard=0;
  access_bus(0,1,1,1);expect_read(4,1);access_bus(1,1,15,1);expect_read(4,1);
  access_bus(20,0,0,1);access_bus(8,8,15,1);access_bus(0,3,15,1);
  selected=0;@(negedge c);valid=1;addr=0;data=1;strb=15;
  repeat(5)@(negedge c);if(ready || run)$fatal(1,"deselected bank acted");valid=0;selected=1;
  access_bus(12,1,15,0);if(fault)$fatal(1,"fault clear failed");expect_read(4,1);
  rst=0;repeat(4)@(negedge c);rst=1;repeat(8)@(negedge c);
  if(ov || uv || fault || run || gr)$fatal(1,"joint reset did not clear/hold");
  $display("PASS bounded update saturation preserves two records/sticky overflow; guest relative bus held-once, epoch/evidence/busy/hard-failure, alignment/partial/decode/reset guards");$finish;
 end
 initial begin #200000;$fatal(1,"timeout");end
endmodule
