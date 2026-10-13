`timescale 1ns/1ps
module tb_companion_diagnostic_bus;
 reg clk=0;always #5 clk=~clk;
 reg rst=0,select=1,valid=0;reg [7:0] addr=0;reg [31:0] wd=0;reg [3:0] ws=0;
 wire ready,err;wire [31:0] rd;wire submit,cancel,ack,copy,take;wire [15:0] slot;wire [47:0] offset;
 wire [8:0] bytes,copyoff;wire [31:0] acktag,copytag;
 reg idle=1,flight=0,submitready=1,failed=0,sv=0,cr=1,cv=0,ce=0,clockok=1;
 reg [31:0] st=99,ms=32'hfffffffe;reg [8:0] sb=65;reg [2:0] se=0;reg [7:0] cd=8'ha7;
 integer submits=0,acks=0,cancels=0,copies=0;
 companion_diagnostic_bus bus(clk,rst,select,valid,addr,wd,ws,ready,rd,err,submit,submitready,slot,offset,bytes,
  idle,flight,failed,sv,st,sb,se,cancel,ack,acktag,copy,cr,copytag,copyoff,cv,take,cd,ce,clockok,ms);
 always @(posedge clk)begin
  if(submit)submits<=submits+1;if(ack)acks<=acks+1;if(cancel)cancels<=cancels+1;
  if(copy && !cv)copies<=copies+1;
 end
 task transact(input [7:0] a,input [31:0] d,input [3:0] strobes,input bit bad,input [31:0] expected);
 begin @(negedge clk);addr=a;wd=d;ws=strobes;valid=1;wait(ready);@(negedge clk);
  if(err!==bad || (!strobes && rd!==expected))$fatal(1,"bus response a=%h err=%b data=%h",a,err,rd);
  repeat(5)@(negedge clk);if(!ready)$fatal(1,"held ready changed");
  valid=0;@(negedge clk);end endtask
 initial begin
  repeat(2)@(negedge clk);rst=1;
  transact('h00,'h345,15,0,0);transact('h04,'hfff00001,15,0,0);transact('h08,'h1234,15,0,0);transact('h0c,65,15,0,0);
  transact('h10,1,15,0,0);if(submits!=1 || slot!='h345 || offset!==48'h1234fff00001 || bytes!=65)$fatal(1,"submit capture/dedup");
  idle=0;flight=1;submitready=0;sv=1;
  transact('h14,0,0,0,'h2c);transact('h18,0,0,0,99);transact('h1c,0,0,0,65);
  transact('h04,0,15,1,0);transact('h20,98,15,0,0);transact('h10,2,15,1,0);
  transact('h14,0,0,0,'h6c);transact('h10,8,15,0,0);transact('h14,0,0,0,'h2c);
  transact('h20,99,15,0,0);transact('h24,3,15,0,0);
  @(negedge clk);addr='h28;ws=0;valid=1;repeat(6)@(negedge clk);
  if(ready || !copy || copytag!=99 || copyoff!=3)$fatal(1,"copy did not wait");
  cv=1;wait(ready);@(negedge clk);if(err || rd!='ha7 || !take)$fatal(1,"copy response");
  cv=0;repeat(4)@(negedge clk);if(copy)$fatal(1,"held copy duplicated");valid=0;@(negedge clk);
  cv=1;ce=1;transact('h28,0,0,1,'h100);cv=0;ce=0;
  transact('h10,2,15,0,0);transact('h10,4,15,0,0);if(acks!=1 || cancels!=1)$fatal(1,"control held duplicate");
  transact('h2c,0,0,0,'hfffffffe);transact('h30,0,0,0,1);
  transact('h31,0,0,1,0);transact('h00,0,1,1,0);transact('h70,0,0,1,0);
  clockok=0;transact('h2c,0,0,1,0);
  select=0;valid=1;repeat(5)@(negedge clk);if(ready || submit || ack || cancel)$fatal(1,"unselected bus response");
  $display("PASS diagnostic bus:staging/control/status/ticket/copy-wait/time/ABI/held dedup/alignment/strobes/decode guards");$finish;
 end
 initial begin #100000;$fatal(1,"bus timeout");end
endmodule
