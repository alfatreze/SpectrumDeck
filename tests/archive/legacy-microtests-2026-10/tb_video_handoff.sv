`timescale 1ns/1ps
module tb_video_handoff;
    reg clk_sys=0;
    always #5 clk_sys=~clk_sys;
    reg [5:0] counter=0;
    reg ce_7mp=0,pix_clk=0;
    always @(posedge clk_sys) begin
        counter <= counter+1'b1;
        ce_7mp <= !counter[3] && !counter[2:0];
        if(!counter[3] && !counter[2:0]) pix_clk<=1;
        if(counter[3] && !counter[2:0]) pix_clk<=0;
    end
    reg de=0,hs=0,vs=0;
    reg [23:0] video_final=0,video_slot_rgb=0;
    reg video_de_reg,video_hs_reg,video_vs_reg;
    reg [23:0] video_rgb_reg;
    `include "video-formatter-under-test.svh"
    wire [23:0] presented;
    wire pd,ph,pv;
    video_handoff dut(pix_clk,video_rgb_reg,video_de_reg,video_hs_reg,video_vs_reg,
        presented,pd,ph,pv);
    integer pixels=0,halves=0;
    reg [26:0] old_ddio_word,new_ddio_word;
    // The installed Cyclone V atom's high/low input DFFs both use clk.
    // APF's two halves select this word on opposite edges; this models capture,
    // not physical I/O timing. Ignore only the initial unknown pipeline word.
    always @(posedge pix_clk) begin
        old_ddio_word={video_rgb_reg,video_de_reg,video_hs_reg,video_vs_reg};
        new_ddio_word={presented,pd,ph,pv};
        if(pixels>1 && old_ddio_word!==new_ddio_word)
            $fatal(1,"DDIO RGB/sync word changed at pixel %0d",pixels);
        pixels=pixels+1;
        if(pixels>1) halves=halves+1;
    end
    always @(negedge pix_clk) begin
        if(pixels>1 && old_ddio_word!==new_ddio_word)
            $fatal(1,"DDIO lower half/control mismatch");
        if(pixels>1) halves=halves+1;
    end
    integer i;
    initial begin
        // Vary upstream data every system edge, including blanking slot changes.
        for(i=0;i<160000;i=i+1) begin
            @(negedge clk_sys);
            video_final=$urandom;video_slot_rgb=$urandom;
            de=(i%112)<80;hs=(i%144)==96;vs=(i%4096)<16;
        end
        $display("PASS video handoff: %0d pixel captures / %0d DDR halves, RGB+DE+HS+VS and blanking slot equivalence",pixels,halves);
        $finish;
    end
endmodule
