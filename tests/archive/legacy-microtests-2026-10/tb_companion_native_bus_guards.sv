`timescale 1ns/1ps
module tb_companion_native_bus_guards;
 reg clk=0;always #5 clk=~clk;
 reg rst=0,ns=0,os=0,valid=0;reg [7:0] address=0;reg [31:0] data=0;reg [3:0] strobes=0;
 wire ready,error;wire [31:0] rd;
 reg idle=1,download=0,complete=0,busy=0,fi=1,fo=0;reg [2:0] result=0;
 wire owned,fault,request,ack;wire [31:0] bytes,low;wire [15:0] high,slot;wire [7:0] index;
 companion_native_ioctl_bus dut(clk,rst,ns,os,valid,address,data,strobes,ready,rd,error,
  idle && !request,download,complete,result,busy,fi,fo,owned,fault,request,ack,bytes,low,high,slot,index);
 task access(input owner,input [7:0] a,input [31:0] d,input [3:0] st,input bad);begin
  @(negedge clk);ns=!owner;os=owner;valid=1;address=a;data=d;strobes=st;
  @(negedge clk);if(!ready || error!==bad)$fatal(1,"response owner=%0d address=%h error=%b",owner,a,error);
  @(negedge clk);valid=0;ns=0;os=0;@(negedge clk);
 end endtask
 task clear_fault;begin access(1,12,1,15,0);if(fault)$fatal(1,"fault clear");end endtask
 initial begin
  repeat(3)@(negedge clk);rst=1;repeat(3)@(negedge clk);
  access(1,8,0,0,0);if(rd!=1)$fatal(1,"ABI");
  access(0,0,23,15,1);if(bytes || owned)$fatal(1,"unowned write side effect");clear_fault();
  busy=1;access(1,0,1,15,1);if(owned)$fatal(1,"busy claim");busy=0;clear_fault();
  fo=1;access(1,0,1,15,1);if(owned)$fatal(1,"pending frontend claim");fo=0;clear_fault();
  fi=0;access(1,0,1,15,1);if(owned)$fatal(1,"active frontend claim");fi=1;clear_fault();
  // Holding claim must not execute a second claim that faults the reservation.
  @(negedge clk);os=1;valid=1;address=0;data=1;strobes=15;
  repeat(8)@(negedge clk);if(!owned || fault || error)$fatal(1,"held claim repeated");
  valid=0;os=0;repeat(2)@(negedge clk);
  access(0,0,1025,15,0);access(0,4,16'h1234,15,0);access(0,8,32'hfffffffa,15,0);
  access(0,12,1,15,0);access(0,36,8'h81,15,0);
  if(bytes!=1025 || high!=16'h1234 || low!=32'hfffffffa || slot!=1 || index!=8'h81)$fatal(1,"descriptor");
  access(0,4,32'h10000,15,1);access(0,12,32'h10000,15,1);access(0,36,256,15,1);
  if(high!=16'h1234 || slot!=1 || index!=8'h81)$fatal(1,"range write side effect");clear_fault();
  access(0,16,1,15,0);access(1,0,2,15,1);if(!owned || !request)$fatal(1,"occupied release");
  download=1;complete=1;result=3;
  access(0,16,0,0,0);if(rd!=1 || !request)$fatal(1,"read download changed request");
  access(0,32,0,0,0);if(rd!=1 || ack)$fatal(1,"read complete changed ACK");
  access(0,36,0,0,0);if(rd!=3 || index!=8'h81)$fatal(1,"error read/index alias");
  access(0,16,0,15,0);access(0,32,1,15,0);if(request || !ack)$fatal(1,"request ACK");
  idle=0;access(1,0,2,15,1);if(!owned)$fatal(1,"nonidle release");idle=1;
  busy=1;access(1,0,2,15,1);if(!owned)$fatal(1,"undrained release");busy=0;
  access(1,0,2,15,0);if(owned)$fatal(1,"idle release blocked");clear_fault();
  access(0,0,7,1,1);access(0,1,7,15,1);access(0,40,7,15,1);access(1,16,0,0,1);
  if(bytes!=1025)$fatal(1,"guard changed descriptor");clear_fault();
  @(negedge clk);ns=1;os=1;valid=1;address=0;data=1;strobes=15;
  @(negedge clk);if(!error || owned)$fatal(1,"overlapping selects");
  valid=0;ns=0;os=0;repeat(2)@(negedge clk);clear_fault();
  @(negedge clk);valid=1;data=1;repeat(3)@(negedge clk);if(ready || owned)$fatal(1,"deselected acted");valid=0;
  rst=0;repeat(2)@(negedge clk);rst=1;repeat(2)@(negedge clk);
  if(owned || fault || request || ack || bytes || low || high || slot || index)$fatal(1,"reset");
  $display("PASS native reservation bus: held-once, whole-lifetime claim/release, exact staging/error aliases, range/alignment/partial/decode/selection/reset guards");$finish;
 end
 initial begin #20000;$fatal(1,"timeout");end
endmodule
