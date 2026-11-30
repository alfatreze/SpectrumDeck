`timescale 1ns/1ps
// Test the local release and the actual MMC reset consumer extracted by runner.
module tb_guest_reset;
    reg clk_sys=0, running=1, reset_n=0;
    always begin #5; if(running) clk_sys=~clk_sys; end
    wire guest_reset_n;
    reset_release guest_release(clk_sys, reset_n, guest_reset_n);
    reg [1:0] img_mounted=0;
    reg [63:0] img_size=0, status=0;
    reg reset=0;
    `include "guest-mmc-under-test.svh"
    integer i, edges;
    initial begin
        #2; reset_n=1;
        for(edges=1;edges<=3;edges=edges+1) begin
            @(posedge clk_sys); #1;
            if(guest_reset_n !== (edges==3)) $fatal(1,"Early/late reset release");
            if(vhd_en!==0) $fatal(1,"MMC enabled during reset");
        end
        @(negedge clk_sys); img_mounted=2; img_size=64'h100;
        @(posedge clk_sys); #1;
        if(vhd_en!==1) $fatal(1,"Mount not observed after release");
        for(i=0;i<20;i=i+1) begin
            @(negedge clk_sys); img_mounted=0; reset=1; status[31:30]=2;
            @(posedge clk_sys); #1;
            if(vsd_sel!==1 || mmc_mode!==2) $fatal(1,"Guest reset changed mounted MMC selection");
            @(negedge clk_sys); reset=0; running=0;
            #2; reset_n=0; #1;
            if(guest_reset_n!==0) $fatal(1,"Assertion requires running clock");
            #11; reset_n=1; #41;
            if(guest_reset_n!==0) $fatal(1,"Release escaped stopped clock");
            running=1;
            for(edges=1;edges<=3;edges=edges+1) begin
                @(posedge clk_sys); #1;
                if(guest_reset_n !== (edges==3)) $fatal(1,"Stopped-clock release incorrect");
                if(vhd_en!==0) $fatal(1,"MMC reset consumer did not clear");
            end
            @(negedge clk_sys); img_mounted=2;
            @(posedge clk_sys); #1;
            if(vhd_en!==1) $fatal(1,"Remount failed");
        end
        $display("PASS guest reset: three-edge release, 20 stopped-clock resets, actual MMC mount/selection consumer");
        $finish;
    end
    initial begin #10000; $fatal(1,"Timeout"); end
endmodule
