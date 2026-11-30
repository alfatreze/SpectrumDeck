`timescale 1ns/1ps
module track_time_case #(parameter [19:0] CYCLES=1800)(output reg done=0);
    reg clk=0,enable=0;
    reg [7:0] sectors=0;
    wire [19:0] result;
    localparam [19:0] TRACK_TIME=CYCLES*8'd200;
    reg [19:0] expected,previous;
    integer i,j;
    always #5 clk=~clk;
    track_time_rom #(.CYCLES(CYCLES)) dut(clk,enable,sectors,result);
    initial begin
        for(i=0;i<256;i=i+1) begin
            @(negedge clk);enable=1;sectors=i;
            expected=i==0?CYCLES:TRACK_TIME/i;
            @(posedge clk);#1;
            if(result!==expected) $fatal(1,"Arithmetic changed CYCLES=%0d sectors=%0d",CYCLES,i);
            @(negedge clk);enable=0;previous=result;
            for(j=0;j<3;j=j+1) begin
                sectors=$urandom;@(posedge clk);#1;
                if(result!==previous) $fatal(1,"ROM output changed while enable stopped");
                @(negedge clk);
            end
        end
        done=1;
    end
endmodule
module tb_track_time_rom;
    wire a,b,c;
    track_time_case #(.CYCLES(1800)) normal(a);
    track_time_case #(.CYCLES(4000)) default_parameter(b);
    track_time_case #(.CYCLES(10000)) original_width_overflow(c);
    initial begin wait(a&&b&&c);
        $display("PASS track-time ROM: all 256 divisors at three parameter values, original truncation/zero fallback, 2304 enabled-clock stalls");$finish;end
    initial begin #100000;$fatal(1,"Track-time ROM timeout");end
endmodule
