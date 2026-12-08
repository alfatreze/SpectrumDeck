// SPDX-License-Identifier: MIT
// 1-cycle clk_56 input-pipelined 8-mode video FX processor (0 DSPs, pure shift/add).
// Input stage registers rgb_in/de/ce_pix_7m on clk_56 to split clk_sys -> clk_56 from FX math.
// Mode is latched on vbl so mid-frame mode changes never tear.
module sd_video_fx (
    input  wire        clk_56,
    input  wire        ce_pix_7m,
    input  wire        de,
    input  wire        vbl,
    input  wire [2:0]  mode,
    input  wire [23:0] rgb_in,
    output reg  [23:0] rgb_out
);
    /* verilator lint_off PROCASSINIT */
    reg [2:0]  mode_frame  = 3'd0;
    reg [23:0] cur_rgb_q   = 24'd0;
    reg        de_q        = 1'b0;
    reg        ce_pix_7m_q = 1'b0;
    reg        de_d1       = 1'b0;
    reg [23:0] prev_rgb    = 24'd0;
    /* verilator lint_on PROCASSINIT */

    always @(posedge clk_56) begin
        if (vbl) begin
            mode_frame <= mode;
        end
        cur_rgb_q   <= rgb_in;
        de_q        <= de;
        ce_pix_7m_q <= ce_pix_7m;
        if (ce_pix_7m_q) begin
            de_d1    <= de_q;
            prev_rgb <= de_q ? cur_rgb_q : 24'd0;
        end
    end

    wire [7:0] c_r = cur_rgb_q[23:16];
    wire [7:0] c_g = cur_rgb_q[15:8];
    wire [7:0] c_b = cur_rgb_q[7:0];

    // Use current pixel on pixel 0 of each active line to prevent left-edge dark bleed.
    wire [7:0] p_r = de_d1 ? prev_rgb[23:16] : c_r;
    wire [7:0] p_g = de_d1 ? prev_rgb[15:8]  : c_g;
    wire [7:0] p_b = de_d1 ? prev_rgb[7:0]   : c_b;

    // Horizontal edge smoothing: (cur * 5 + prev * 3) >> 3.
    /* verilator lint_off UNUSEDSIGNAL */
    wire [10:0] sum_r = ({3'b0, c_r} << 2) + {3'b0, c_r} + ({3'b0, p_r} << 1) + {3'b0, p_r};
    wire [10:0] sum_g = ({3'b0, c_g} << 2) + {3'b0, c_g} + ({3'b0, p_g} << 1) + {3'b0, p_g};
    wire [10:0] sum_b = ({3'b0, c_b} << 2) + {3'b0, c_b} + ({3'b0, p_b} << 1) + {3'b0, p_b};
    /* verilator lint_on UNUSEDSIGNAL */

    wire [7:0] s_r = sum_r[10:3];
    wire [7:0] s_g = sum_g[10:3];
    wire [7:0] s_b = sum_b[10:3];

    // BT.601 luma from smoothed RGB: (2*R + 5*G + 1*B) >> 3.
    /* verilator lint_off UNUSEDSIGNAL */
    wire [10:0] y_sum = ({3'b0, s_r} << 1) + ({3'b0, s_g} << 2) + {3'b0, s_g} + {3'b0, s_b};
    /* verilator lint_on UNUSEDSIGNAL */
    wire [7:0]  ys    = y_sum[10:3];

    function automatic [7:0] sat8(input [9:0] v);
        sat8 = (v[9:8] != 2'b00) ? 8'hFF : v[7:0];
    endfunction

    function automatic [7:0] sc_boost(input [7:0] c);
        if (c >= 8'd128)
            sc_boost = sat8({2'b0, c} + {2'b0, ((8'd255 - c) >> 2)});
        else
            sc_boost = c - (c >> 2);
    endfunction

    always_comb begin
        case (mode_frame)
            3'd0:    rgb_out = cur_rgb_q;
            3'd1:    rgb_out = {s_r, s_g, s_b};
            3'd2:    rgb_out = {sat8({2'b0, s_r} + {2'b0, (s_r >> 4)}), s_g, (s_b - (s_b >> 3))};
            3'd3:    rgb_out = {(ys >> 4), ys, (ys >> 3)};
            3'd4:    rgb_out = {ys, ((ys >> 1) + (ys >> 2)), (ys >> 4)};
            3'd5:    rgb_out = {ys, ys, ys};
            3'd6:    rgb_out = {sc_boost(s_r), sc_boost(s_g), sc_boost(s_b)};
            3'd7:    rgb_out = {((s_r >> 1) + (s_r >> 2)), ((s_g >> 1) + (s_g >> 3)), (s_b >> 1)};
            default: rgb_out = cur_rgb_q;
        endcase
    end
endmodule
