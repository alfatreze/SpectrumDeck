`timescale 1ns/1ps
`include "saa-registers-under-test.svh"
module tb_saa_bus_port #(parameter PHASE_NS=3);
    reg clk_sys=0,clk_aud=0,reset_n=0;
    always #5 clk_sys=~clk_sys;
    // Related 2:1 clocks, with the audio edge between system edges.
    initial begin #(PHASE_NS); forever #10 clk_aud=~clk_aud; end
    reg cs_n=1,a0=0,wr_n=1;
    reg [7:0] data=0;
    wire lcs,la,lwr,lrst;
    wire [7:0] ld;
    saa_bus_port port(clk_aud,reset_n,cs_n,a0,wr_n,data,lcs,la,lwr,lrst,ld);
    wire [172:0] old_state,new_state;
    wire old_write,new_write;
    saa_registers original(clk_aud,reset_n,cs_n,a0,wr_n,data,old_state,old_write);
    saa_registers pipelined(clk_aud,lrst,lcs,la,lwr,ld,new_state,new_write);
    reg [172:0] previous_old;
    reg previous_write;
    integer warmup=0,checked=0,writes=0;
    always @(negedge clk_aud) begin
        if(!reset_n) warmup=0;
        else begin
            if(warmup>=2) begin
                if(new_state!==previous_old || new_write!==previous_write)
                    $fatal(1,"Pipelined SAA register/write trace changed");
                checked=checked+1;
                if(new_write) writes=writes+1;
            end
            warmup=warmup+1;
        end
        previous_old=old_state;previous_write=old_write;
    end
    task write_bus(input bit address_write,input [7:0] value,input bit selected,input integer length);
        begin
            @(negedge clk_sys);a0=address_write;data=value;cs_n=!selected;wr_n=0;
            repeat(length) @(negedge clk_sys);
            wr_n=1;cs_n=1;
            repeat(4) @(negedge clk_sys);
        end
    endtask
    integer i,j;
    initial begin
        repeat(5) @(negedge clk_aud);reset_n=1;
        repeat(4) @(negedge clk_aud);
        for(j=0;j<5;j=j+1) begin
            for(i=0;i<32;i=i+1) begin
                write_bus(1,i,1,2+j);
                write_bus(0,$urandom,1,2+j);
                write_bus(0,$urandom,0,2+j); // deselected writes must stay inert
            end
            reset_n=0;repeat(3) @(negedge clk_aud);reset_n=1;
            repeat(4) @(negedge clk_aud);
        end
        repeat(8) @(negedge clk_aud);
        if(writes!=320) $fatal(1,"Missing or duplicate selected SAA writes: %0d",writes);
        // A write held across reset must not create a fresh falling edge.
        // Also discard a falling edge captured while reset is asserted.
        write_bus(1,5,1,4);
        @(negedge clk_sys);reset_n=0;wr_n=0;cs_n=0;a0=0;data=8'hff;
        repeat(4) @(negedge clk_aud);reset_n=1;
        repeat(5) @(negedge clk_aud);
        if(new_state!==old_state || new_state!==173'b0)
            $fatal(1,"Held reset write was replayed");
        @(negedge clk_sys);wr_n=1;cs_n=1;
        repeat(4) @(negedge clk_aud);
        $display("PASS SAA bus: phase=%0d, %0d selected writes / %0d audio-edge traces, all registers, short/held/deselected writes and reset",PHASE_NS,writes,checked);
        $finish;
    end
endmodule
