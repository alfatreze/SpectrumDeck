`timescale 1ns/1ps
module tb_companion_metadata_bus;
 reg clk=0;always #5 clk=~clk;
 reg reset_n=0,selected=1,valid=0;reg [7:0] address=0;reg [3:0] strobes=0;
 reg configured=1,resolved=1,present=1,duplicate=0;
 reg [47:0] size_bytes=48'h123456789abc;reg [31:0] epoch=32'h123;
 wire ready,error;wire [31:0] data;
 companion_catalog_metadata_bus dut(clk,reset_n,selected,valid,address,strobes,configured,resolved,present,duplicate,size_bytes,epoch,ready,error,data);
 task read(input [7:0] a,input [31:0] expected,input expected_error);
 begin @(negedge clk);address=a;strobes=0;valid=1;@(negedge clk);
 if(!ready || error!==expected_error || data!==expected)$fatal(1,"metadata bus address %h got %h error %b",a,data,error);
 valid=0;@(negedge clk);end endtask
 initial begin
 repeat(3)@(negedge clk);reset_n=1;
 read(8'h04,0,1);read(8'h10,1,0);
 @(negedge clk);address=0;valid=1;@(negedge clk);
 if(!ready || error || data!=11)$fatal(1,"flags");
 size_bytes=48'hdead87654321;epoch=32'h456;duplicate=1;
 repeat(5)@(negedge clk);valid=0;@(negedge clk);
 read(4,32'h123,0);read(8,32'h56789abc,0);read(12,32'h1234,0);
 read(0,15,0);read(4,32'h456,0);read(8,32'h87654321,0);read(12,32'hdead,0);
 read(1,0,1);read(20,0,1);
 @(negedge clk);address=0;strobes=15;valid=1;@(negedge clk);
 if(!ready || !error || data)$fatal(1,"write accepted");valid=0;@(negedge clk);strobes=0;
 selected=0;valid=1;repeat(3)@(negedge clk);if(ready)$fatal(1,"unselected response");valid=0;selected=1;
 configured=0;resolved=0;present=0;duplicate=0;read(0,0,0);
 @(negedge clk);reset_n=0;@(negedge clk);reset_n=1;read(4,0,1);
 $display("PASS metadata bus: ABI/coherent latch/held-once/aligned read-only/decode/config/reset");$finish;
 end
endmodule
