// The formatter updates on ce_7mp, aligned with pix_clk's rising edge.
// APF DDIO inputs also capture on that edge. Capture the complete word halfway
// through the pixel so the next DDIO edge sees the same previous formatter word
// with half-cycle setup/hold margin. RGB and controls must move together.
module video_handoff(
    input wire pixel_clk,
    input wire [23:0] rgb,
    input wire de, hs, vs,
    output reg [23:0] out_rgb,
    output reg out_de, out_hs, out_vs
);
    (* preserve *) reg [26:0] staged;
    always @(negedge pixel_clk) staged <= {rgb,de,hs,vs};
    always @* {out_rgb,out_de,out_hs,out_vs} = staged;
endmodule
