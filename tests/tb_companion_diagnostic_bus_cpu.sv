`timescale 1ns/1ps
module tb_companion_diagnostic_bus_cpu;
 reg clk=0;always #5 clk=~clk;
 reg rst=0;
 wire valid;wire [31:0] address,wd,rd;wire [3:0] ws;wire ready,trap;
 reg [31:0] rom[0:255];initial $readmemh("probe.hex",rom);
 wire selected=address[31:8]==24'h500000;
 wire busready,buserror;wire [31:0] busdata;
 assign ready=address[31:28]==0?valid:selected?busready:valid;
 assign rd=address[31:28]==0?rom[address[9:2]]:busdata;
 picorv32 #(.COMPRESSED_ISA(0),.ENABLE_MUL(0),.ENABLE_DIV(0)) cpu(
  .clk(clk),.resetn(rst),.trap(trap),.mem_valid(valid),.mem_ready(ready),.mem_addr(address),
  .mem_wdata(wd),.mem_wstrb(ws),.mem_rdata(rd),.irq(32'b0));
 wire submit,cancel,ack,copy,take;wire [15:0] slot;wire [47:0] offset;wire [8:0] bytes,at;
 wire [31:0] acktag,copytag;reg cv=0;integer delay=0,submits=0,acks=0,cancels=0,copies=0,faults=0;
 companion_diagnostic_bus bus(clk,rst,selected,valid,address[7:0],wd,ws,busready,busdata,buserror,
  submit,1'b1,slot,offset,bytes,1'b1,1'b1,1'b0,1'b1,32'd85,9'd65,3'b0,
  cancel,ack,acktag,copy,1'b1,copytag,at,cv,take,8'd123,1'b0,1'b1,32'h1234);
 always @(posedge clk)if(rst)begin
  if(trap)$fatal(1,"Pico trap");
  if(valid && selected && busready && buserror)begin
   if(address!=32'h50000000 || ws!=1)$fatal(1,"Pico unexpected diagnostic rejection");faults<=faults+1;end
  if(submit)begin submits<=submits+1;if(slot!='h345 || offset!==48'h123412345678 || bytes!=65)$fatal(1,"Pico descriptor");end
  if(ack)begin acks<=acks+1;if(acktag!=85)$fatal(1,"Pico ack tag");end
  if(cancel)cancels<=cancels+1;
  if(copy && !cv)begin delay<=delay+1;if(delay==5)begin cv<=1;copies<=copies+1;end end
  if(take)begin cv<=0;delay<=0;end
  if(valid && ready && address==32'h60000000 && |ws)begin
   if(wd!==32'h1234abcd || submits!=1 || acks!=1 || cancels!=1 || copies!=1 || faults!=1)$fatal(1,"Pico bus probe failed data=%h counts=%d/%d/%d/%d",wd,submits,acks,cancels,copies);
   $display("PASS actual Pico diagnostic bus:RV32I staged submit/status/guarded copy/ack/cancel/time/ABI, held requests once");$finish;
  end
 end
 initial begin repeat(8)@(negedge clk);rst=1;end
 initial begin #1000000;$fatal(1,"Pico diagnostic bus timeout");end
endmodule
