`timescale 1ns/1ps
module tb_companion_supervisor_adapter;
 reg clk=0;always #5 clk=~clk;
 reg rst=0,submit=0,grant=0,rejected=0,busy=0,accepted=0,rv=0,cancel=0,ack=0,release_received=0;
 reg [15:0] slot=16'h345;reg [47:0] offset=48'h123456789abc;reg [8:0] bytes=65;
 reg [31:0] ticket=1,rticket=1,ackticket=1;reg [8:0] rbytes=65;reg [2:0] error=0;
 wire ready,offer,flight,failed,idle,sv,take,rel;wire [197:0] packet;
 wire [31:0] sticket,relticket;wire [8:0] sbytes;wire [2:0] serror;
 reg read=0,consume=0;reg [8:0] at=0;reg [31:0] readticket=1;
 wire readready,readvalid,readerror;wire [7:0] data;wire [5:0] addr;
 reg [31:0] ramdata=0;
 // Model the actual one-edge registered RAM return; separate actual BRAM
 // exhaustive and bridge/reader composition tests retain byte/CDC evidence.
 always @(posedge clk)ramdata<=32'ha1b2c300+addr;
 companion_supervisor_adapter #(.BUFFER_BASE(32'h60000000)) adapter(clk,rst,submit,ready,slot,offset,bytes,
  offer,packet,grant,rejected,busy,accepted,ticket,flight,failed,idle,rv,rticket,rbytes,error,
  sv,sticket,sbytes,serror,cancel,ack,ackticket,take,rel,relticket,release_received,
  read,readready,readticket,at,readvalid,consume,data,readerror,addr,ramdata);
 wire [31:0] ms;wire clock_ok;
 companion_millisecond_clock #(.CLOCK_HZ(7000000)) clock(clk,rst,clock_ok,ms);
 wire bad_ok;wire [31:0] bad_ms;
 companion_millisecond_clock #(.CLOCK_HZ(1001)) badclock(clk,rst,bad_ok,bad_ms);
 wire off_ok;wire [31:0] off_ms;
 companion_millisecond_clock disabled(clk,rst,off_ok,off_ms);
 task edge_step;begin @(negedge clk);end endtask
 task start(input integer n);
 begin wait(ready);bytes=n;submit=1;edge_step();submit=0;edge_step();
  if(!offer || !flight || packet!=={slot,offset[31:0],offset[47:32],32'h60000000,32'(n),6'b010000,64'b0})$fatal(1,"submit descriptor");
  busy=1;grant=1;edge_step();grant=0;repeat(3)edge_step();accepted=1;edge_step();accepted=0;edge_step();
 end endtask
 task drain;
 begin wait(rel);if(relticket!=ticket)$fatal(1,"release wrong ticket");
  repeat(3)edge_step();if(idle || !flight)$fatal(1,"release not drain");
  release_received=1;edge_step();release_received=0;edge_step();
  repeat(3)edge_step();if(idle || !flight)$fatal(1,"busy drained early");
  busy=0;rv=0;repeat(3)edge_step();if(!idle || flight)$fatal(1,"drain did not free");
 end endtask
 initial begin
  repeat(2)edge_step();rst=1;edge_step();start(65);
  rv=1;edge_step();if(!sv || sticket!=1 || sbytes!=65)$fatal(1,"status snapshot");
  ackticket=0;ack=1;edge_step();ack=0;edge_step();if(rel || !sv)$fatal(1,"stale ack revoked");
  read=1;at=3;wait(readvalid);edge_step();if(readerror || data!=8'ha1)$fatal(1,"copy byte");
  consume=1;edge_step();consume=0;read=0;
  ackticket=1;ack=1;edge_step();ack=0;drain();
  ticket=2;rticket=2;start(64);cancel=1;edge_step();cancel=0;
  repeat(8)edge_step();if(sv || idle || !flight)$fatal(1,"cancel freed active command");
  rv=1;edge_step();wait(take);edge_step();rv=0;
  drain();
  // Cancel before grant/acceptance still finishes the submitted command safely.
  ticket=3;rticket=3;bytes=16;wait(ready);submit=1;edge_step();submit=0;cancel=1;edge_step();cancel=0;
  repeat(3)edge_step();if(!offer || !flight || rel)$fatal(1,"preaccept cancel escaped");
  grant=1;busy=1;edge_step();grant=0;accepted=1;edge_step();accepted=0;
  repeat(3)edge_step();rv=1;wait(take);edge_step();rv=0;drain();
  // Invalid lengths rejected before transport admission.
  bytes=0;submit=1;edge_step();submit=0;edge_step();if(!failed || offer || flight)$fatal(1,"zero admission");
  bytes=257;submit=1;edge_step();submit=0;edge_step();if(!failed || offer || flight)$fatal(1,"large admission");
  // Exact cycle-derived milliseconds and rollover, including disabled default.
  rst=0;edge_step();rst=1;
  repeat(6999)edge_step();if(ms!=0)$fatal(1,"early millisecond");edge_step();if(ms!=1 || !clock_ok || off_ok || off_ms!=0 || bad_ok || bad_ms!=0)$fatal(1,"clock divisor");
  clock.milliseconds=32'hffffffff;clock.cycles=6999;edge_step();if(ms!=0)$fatal(1,"millisecond rollover");
  $display("PASS supervisor adapter:descriptor/status/copy/ticket ack/early cancel/late result/release/drain/bounds; clock7000 cycles and rollover");$finish;
 end
 initial begin #2000000;$fatal(1,"adapter timeout");end
endmodule
