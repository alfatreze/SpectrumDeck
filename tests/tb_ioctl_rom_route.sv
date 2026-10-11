`timescale 1ns/1ps
`include "guest-memory-under-test.svh"
module tb_ioctl_rom_route;
    reg clk=0,reset_n=0,download=0,wr=0;
    always #5 clk=~clk;
    reg [31:0] address=0;
    reg [7:0] data=0,index=0;
    reg [15:0] id=0;
    wire gd,gw,gp,gr;
    wire [31:0] ga;
    wire [7:0] gb,gi;
    wire [15:0] gid;
    ioctl_guest_port port(clk,reset_n,download,wr,address,data,index,id,
        gd,gw,gp,ga,gb,gi,gid,gr);
    wire [24:0] old_addr,new_addr;
    wire [7:0] old_data,new_data;
    wire old_we,new_we,old_rd,new_rd;
    // Same captured tuple, comparing the original combinational predicate
    // with the new matched register through the actual core memory mux.
    ioctl_memory_mux original(clk,gd,gw,ga,gb,gid,gi,
        old_addr,old_data,old_we,old_rd,gd && gid==16'h200);
    ioctl_memory_mux revised(clk,gd,gw,ga,gb,gid,gi,
        new_addr,new_data,new_we,new_rd,gr);
    integer comparisons=0,rom_cycles=0,i,j;
    always @(negedge clk) begin
        if(gr !== (gd && gid==16'h200)) $fatal(1,"Mismatched ROM predicate");
        if({old_addr,old_data,old_we,old_rd} !== {new_addr,new_data,new_we,new_rd})
            $fatal(1,"Memory selection changed");
        comparisons=comparisons+1;
        if(gr) rom_cycles=rom_cycles+1;
    end
    task drive(input [15:0] slot,input bit active,input [31:0] position);
        begin
            @(posedge clk);#1;
            id=slot;download=active;address=position;data=position[7:0];
            index=slot[7:0];wr=active && position[0];
        end
    endtask
    initial begin
        repeat(4) @(posedge clk);#1;reset_n=1;
        // Exhaustive slot identity with download both enabled and disabled.
        for(j=0;j<2;j=j+1)
            for(i=0;i<65536;i=i+1) drive(i,j!=0,{i[15:0],i[15:0]});
        // Back-to-back route transitions, held writes and offset carry edges.
        for(i=0;i<1024;i=i+1) begin
            drive(16'h200,1,32'h00ffffff+i);
            drive(16'h201,1,32'h014bffff+i);
            drive(16'h200,0,32'hffffffff-i);
        end
        drive(16'h200,1,25'h1ffffff);
        repeat(4) @(posedge clk);
        #2;reset_n=0;#1;
        if(gr || gd || gw || gp) $fatal(1,"Reset left a ROM route/write active");
        repeat(4) @(posedge clk);#1;reset_n=1;
        drive(16'h100,0,0);repeat(4) @(posedge clk);
        if(rom_cycles<1025) $fatal(1,"ROM route coverage missing");
        $display("PASS ROM route: %0d mux comparisons, all 65536 IDs active/inactive, %0d ROM cycles, route transitions/offset carries/held writes/reset",comparisons,rom_cycles);
        $finish;
    end
    initial begin #2000000; $fatal(1,"Timeout");end
endmodule
