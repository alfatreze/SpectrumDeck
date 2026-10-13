`timescale 1ns/1ps
module tb_companion_payload_reader;
 reg clk=0;always #5 clk=~clk;
 reg accepted=0;reg reset_n=0,result_valid=0,take=0,release_valid=0,request=0,consume=0;
 reg [31:0] ticket=17,request_ticket=17;reg [8:0] count=0,offset=0;reg [2:0] error=0;
 wire ready,valid,failed;wire [7:0] data;wire [5:0] addr;wire [31:0] word;
 reg wr=0;reg [5:0] wa=0;reg [31:0] wd=0;
 bram_block_dp #(.DATA(32),.ADDR(6)) ram(clk,wr,wa,wd,,clk,1'b0,addr,32'b0,word);
 companion_payload_reader reader(clk,reset_n,accepted,ticket,result_valid,ticket,count,error,take,release_valid,ticket,
  request,ready,request_ticket,offset,valid,consume,data,failed,addr,word);
 function automatic [7:0] value(input integer n);value=(n*37+91)&255;endfunction
 integer i,n,reads=0,rejects=0;
 task read_byte(input integer at,input bit bad);
 begin
  wait(ready);@(negedge clk);offset=at;request=1;
  wait(valid);@(negedge clk);
  if(failed!==bad || data!==(bad?8'b0:value(at)))$fatal(1,"guarded byte mismatch at %d bad=%b data=%h",at,bad,data);
  repeat(4)@(negedge clk);
  if(!valid || ready)$fatal(1,"held request/response not stable");
  consume=1;@(negedge clk);consume=0;
  repeat(3)@(negedge clk);if(valid || ready)$fatal(1,"duplicate held request");
  request=0;@(negedge clk);if(bad)rejects=rejects+1;else reads=reads+1;
 end endtask
 initial begin
  repeat(2)@(negedge clk);reset_n=1;
  // Poison/populate every byte, including bytes outside each delivered length.
  for(i=0;i<64;i=i+1)begin wa=i;wd={value(i*4+3),value(i*4+2),value(i*4+1),value(i*4)};wr=1;@(negedge clk);end
  wr=0;accepted=1;@(negedge clk);accepted=0;result_valid=1;
  for(n=1;n<=256;n=n+1)begin count=n;
   for(i=0;i<n;i=i+1)read_byte(i,0);
   read_byte(n,1);read_byte(511,1);
  end
  count=256;request_ticket=ticket-1;read_byte(0,1);request_ticket=ticket;
  error=3;read_byte(0,1);error=0;
  result_valid=0;read_byte(0,1);result_valid=1;
  take=1;read_byte(0,1);take=0;release_valid=1;read_byte(0,1);release_valid=0;
  count=0;read_byte(0,1);count=257;read_byte(0,1);count=256;
  accepted=1;@(negedge clk);accepted=0;
  // Revoke both pending and held valid responses; never expose old data.
  wait(ready);@(negedge clk);offset=7;request=1;@(negedge clk);release_valid=1;
  wait(valid);@(negedge clk);if(!failed || data!=0)$fatal(1,"pending release leaked byte");
  consume=1;@(negedge clk);consume=0;request=0;release_valid=0;repeat(2)@(negedge clk);
  read_byte(0,1);accepted=1;@(negedge clk);accepted=0;
  wait(ready);offset=9;request=1;wait(valid);@(negedge clk);
  if(failed || data!==value(9))$fatal(1,"valid held byte wrong");
  take=1;#1;if(!failed || data!=0)$fatal(1,"held take leaked byte");
  consume=1;@(negedge clk);consume=0;request=0;take=0;
  $display("PASS guarded payload reader:%0d bytes/%0d rejected requests, registered RAM, held dedup, pending/held revoke",reads,rejects);$finish;
 end
 initial begin #100000000;$fatal(1,"reader timeout");end
endmodule
