// SPDX-License-Identifier: MIT
// Unified Shared-DSP Video FX Hub + 2x Scandoubler running on clk_56 with 28 MHz APF output.
//
// Architecture (Cyclone V 5CEBA4F23C8):
//   - 4-line M10K ring buffer (4 x 512 x 25b): captures incoming 7 MHz pixels on wr_row while
//     reading 3 completed preceding lines {wr_row-3, wr_row-2, wr_row-1} in parallel (KB-144 safe).
//   - 3-bank 256x192x10b Temporal Framebuffer (48 M10Ks exact): read on Phase 0, write on Phase 1
//     for GigaScreen (Mode 5), P39 Motion Trail (Mode 8), and Handheld LCD (Mode 11).
//   - Shared Phosphor Curve LUT ROM (1024 x 24b M10K): P31/P39 Green, P3 Amber, Vector Cyan, Sepia.
//   - 1-line PAL Chroma Delay RAM (512 x 16b M10K): 1980s PAL RF U/V delay-line averaging.
//   - 4 Cyclone V DSP blocks in Three-9x9 mode (no async reset, <=9-bit inputs per KB-147):
//       Group 1 (3 DSPs): 3x3 RGB matrix / BT.601 YUV transform
//       Group 2 (1 DSP):  RGB bloom / Adaptive CRT scanline + aperture mask gain
//   - 4x4 Spatial Bayer RGB565 Ordered Dither (bypassed strictly when eff_mode == 0).
//   - KB-239 2-frame slot switch sequencer + KB-014 APF 28 MHz output timing.
module sd_video_fx (
    input  wire        clk_56,
    input  wire        reset_n,
    input  wire        ce_pix_7m,
    input  wire        ce_28,
    input  wire        in_de,
    input  wire        in_hs,
    input  wire        in_vs,
    input  wire        in_vbl,
    input  wire        in_paper,
    input  wire        border_off,
    input  wire        lib_mode,
    input  wire        dither_en,
    input  wire [3:0]  mode_in,
    output reg  [23:0] out_rgb,
    output reg         out_de,
    output reg         out_hs,
    output reg         out_vs,
    output reg         out_vbl,
    output reg         out_ce_pix,
    output reg         out_scale_2x,
    output reg  [10:0] out_slot_idx,
    input  wire [23:0] rgb_in
);

    // ------------------------------------------------------------------------
    // Helpers
    // ------------------------------------------------------------------------
    function automatic [7:0] clamp8_s(input signed [12:0] v);
        begin
            if (v < 13'sd0)
                clamp8_s = 8'd0;
            else if (v > 13'sd255)
                clamp8_s = 8'd255;
            else
                clamp8_s = v[7:0];
        end
    endfunction

    function automatic [7:0] sat8_u(input [9:0] v);
        begin
            sat8_u = (v[9:8] != 2'b00) ? 8'hFF : v[7:0];
        end
    endfunction

    function automatic [23:0] blend_50_50(input [23:0] a, input [23:0] b);
        reg [8:0] sr, sg, sb;
        begin
            sr = {1'b0, a[23:16]} + {1'b0, b[23:16]};
            sg = {1'b0, a[15:8]}  + {1'b0, b[15:8]};
            sb = {1'b0, a[7:0]}   + {1'b0, b[7:0]};
            blend_50_50 = {sr[8:1], sg[8:1], sb[8:1]};
        end
    endfunction

    function automatic [23:0] blend_75_25(input [23:0] a, input [23:0] b);
        reg [9:0] sr, sg, sb;
        begin
            sr = ({2'b0, a[23:16]} << 1) + {2'b0, a[23:16]} + {2'b0, b[23:16]};
            sg = ({2'b0, a[15:8]}  << 1) + {2'b0, a[15:8]}  + {2'b0, b[15:8]};
            sb = ({2'b0, a[7:0]}   << 1) + {2'b0, a[7:0]}   + {2'b0, b[7:0]};
            blend_75_25 = {sr[9:2], sg[9:2], sb[9:2]};
        end
    endfunction

    function automatic [7:0] bayer4x4(input [1:0] y, input [1:0] x);
        begin
            case ({y, x})
                4'd0:  bayer4x4 = 8'd0;
                4'd1:  bayer4x4 = 8'd8;
                4'd2:  bayer4x4 = 8'd2;
                4'd3:  bayer4x4 = 8'd10;
                4'd4:  bayer4x4 = 8'd12;
                4'd5:  bayer4x4 = 8'd4;
                4'd6:  bayer4x4 = 8'd14;
                4'd7:  bayer4x4 = 8'd6;
                4'd8:  bayer4x4 = 8'd3;
                4'd9:  bayer4x4 = 8'd11;
                4'd10: bayer4x4 = 8'd1;
                4'd11: bayer4x4 = 8'd9;
                4'd12: bayer4x4 = 8'd15;
                4'd13: bayer4x4 = 8'd7;
                4'd14: bayer4x4 = 8'd13;
                default: bayer4x4 = 8'd5;
            endcase
        end
    endfunction

    function automatic [8:0] clamp_src_x(input [9:0] xval, input [8:0] xmax);
        begin
            clamp_src_x = (xval > {1'b0, xmax}) ? xmax : xval[8:0];
        end
    endfunction

    function automatic [7:0] sc_curve(input [7:0] c);
        begin
            if (c >= 8'd128)
                sc_curve = sat8_u({2'b0, c} + {2'b0, ((8'd255 - c) >> 4)});
            else
                sc_curve = c - (c >> 4);
        end
    endfunction

    // ------------------------------------------------------------------------
    // 1. Input Registration & Frame Mode / Geometry Latching
    // ------------------------------------------------------------------------
    /* verilator lint_off PROCASSINIT */
    reg        ce_pix_7m_q   = 1'b0;
    reg        in_de_q       = 1'b0;
    reg        in_hs_q       = 1'b0;
    reg        in_vs_q       = 1'b0;
    reg        in_vbl_q      = 1'b0;
    reg        in_paper_q    = 1'b0;
    reg [23:0] rgb_in_q      = 24'd0;

    reg        in_de_s       = 1'b0;
    reg        in_de_s_prev  = 1'b0;
    reg        in_hs_s       = 1'b0;
    reg        in_hs_s_prev  = 1'b0;
    reg        in_vs_s       = 1'b0;
    reg        in_vs_s_prev  = 1'b0;
    reg        in_vbl_s      = 1'b0;
    reg        in_vbl_s_prev = 1'b0;

    reg [3:0]  mode_frame       = 4'd0;
    reg        border_off_frame = 1'b0;
    reg        lib_mode_frame   = 1'b0;
    reg        dither_en_frame  = 1'b1;
    reg        active_2x        = 1'b0;
    reg        switch_pending   = 1'b0;
    reg [1:0]  slot_hold_frames = 2'd0;
    /* verilator lint_on PROCASSINIT */

    wire [3:0]  eff_mode   = lib_mode_frame ? 4'd0 : mode_frame;
    wire        want_2x    = (eff_mode >= 4'd13) && !lib_mode_frame;
    wire [10:0] target_slot_idx = lib_mode_frame ? 11'd2 :
                                  want_2x        ? (border_off_frame ? 11'd4 : 11'd3) :
                                                   (border_off_frame ? 11'd1 : 11'd0);

    // 4-line M10K ring buffer (4 x 512 x 25b: {paper, R, G, B})
    (* ramstyle = "M10K, no_rw_check" *) reg [24:0] ring0 [0:511];
    (* ramstyle = "M10K, no_rw_check" *) reg [24:0] ring1 [0:511];
    (* ramstyle = "M10K, no_rw_check" *) reg [24:0] ring2 [0:511];
    (* ramstyle = "M10K, no_rw_check" *) reg [24:0] ring3 [0:511];

`ifndef SYNTHESIS
// synthesis translate_off
    integer ring_i;
    initial begin
        for (ring_i = 0; ring_i < 512; ring_i = ring_i + 1) begin
            ring0[ring_i] = 25'd0;
            ring1[ring_i] = 25'd0;
            ring2[ring_i] = 25'd0;
            ring3[ring_i] = 25'd0;
        end
    end
// synthesis translate_on
`endif

    /* verilator lint_off PROCASSINIT */
    reg [1:0]  wr_row         = 2'd0;
    reg [8:0]  wr_x           = 9'd0;
    reg [8:0]  active_w_in    = 9'd320;
    reg [8:0]  active_h_in    = 9'd240;
    reg [8:0]  in_lines_done  = 9'd0;
    reg [1:0]  geom_prev      = 2'b00;
    reg        have_meas_h    = 1'b0;

    reg        ring_we        = 1'b0;
    reg [1:0]  ring_wbank     = 2'd0;
    reg [8:0]  ring_waddr     = 9'd0;
    reg [24:0] ring_wdata     = 25'd0;
    reg [8:0]  ring_raddr     = 9'd0;
    reg [24:0] ring_q0 = 25'd0, ring_q1 = 25'd0, ring_q2 = 25'd0, ring_q3 = 25'd0;

    reg        hs_pending_28  = 1'b0;
    reg        vs_pending_28  = 1'b0;
    reg [11:0] hs_period_cnt  = 12'd0;
    reg [11:0] meas_line_28   = 12'd1824;
    /* verilator lint_on PROCASSINIT */

    wire vbl_rise_in = in_vbl_s && !in_vbl_s_prev;
    wire vs_rise_in  = in_vs_s  && !in_vs_s_prev;
    wire hs_rise_in  = in_hs_s  && !in_hs_s_prev;
    wire de_fall_in  = !in_de_s && in_de_s_prev;

    always @(posedge clk_56) begin
        if (ring_we) begin
            case (ring_wbank)
                2'd0: ring0[ring_waddr] <= ring_wdata;
                2'd1: ring1[ring_waddr] <= ring_wdata;
                2'd2: ring2[ring_waddr] <= ring_wdata;
                2'd3: ring3[ring_waddr] <= ring_wdata;
            endcase
        end
    end

    always @(posedge clk_56) begin
        ring_q0 <= ring0[ring_raddr];
        ring_q1 <= ring1[ring_raddr];
        ring_q2 <= ring2[ring_raddr];
        ring_q3 <= ring3[ring_raddr];
    end

    always @(posedge clk_56 or negedge reset_n) begin
        if (!reset_n) begin
            ce_pix_7m_q      <= 1'b0;
            in_de_q          <= 1'b0;
            in_hs_q          <= 1'b0;
            in_vs_q          <= 1'b0;
            in_vbl_q         <= 1'b0;
            in_paper_q       <= 1'b0;
            rgb_in_q         <= 24'd0;
            in_de_s          <= 1'b0;
            in_de_s_prev     <= 1'b0;
            in_hs_s          <= 1'b0;
            in_hs_s_prev     <= 1'b0;
            in_vs_s          <= 1'b0;
            in_vs_s_prev     <= 1'b0;
            in_vbl_s         <= 1'b0;
            in_vbl_s_prev    <= 1'b0;
            mode_frame       <= 4'd0;
            border_off_frame <= 1'b0;
            lib_mode_frame   <= 1'b0;
            dither_en_frame  <= 1'b1;
            active_2x        <= 1'b0;
            switch_pending   <= 1'b0;
            slot_hold_frames <= 2'd0;
            wr_row           <= 2'd0;
            wr_x             <= 9'd0;
            active_w_in      <= 9'd320;
            active_h_in      <= 9'd240;
            in_lines_done    <= 9'd0;
            geom_prev        <= 2'b00;
            have_meas_h      <= 1'b0;
            ring_we          <= 1'b0;
            ring_wbank       <= 2'd0;
            ring_waddr       <= 9'd0;
            ring_wdata       <= 25'd0;
            hs_pending_28    <= 1'b0;
            vs_pending_28    <= 1'b0;
            hs_period_cnt    <= 12'd0;
            meas_line_28     <= 12'd1824;
        end else begin
            ce_pix_7m_q  <= ce_pix_7m;
            in_de_q      <= in_de;
            in_hs_q      <= in_hs;
            in_vs_q      <= in_vs;
            in_vbl_q     <= in_vbl;
            in_paper_q   <= in_paper;
            rgb_in_q     <= rgb_in;

            ring_we <= 1'b0;

            in_de_s_prev  <= in_de_s;
            in_hs_s_prev  <= in_hs_s;
            in_vs_s_prev  <= in_vs_s;
            in_vbl_s_prev <= in_vbl_s;

            if (ce_pix_7m_q) begin
                in_de_s  <= in_de_q;
                in_hs_s  <= in_hs_q;
                in_vs_s  <= in_vs_q;
                in_vbl_s <= in_vbl_q;

                if (in_vbl_q) begin
                    mode_frame       <= mode_in;
                    border_off_frame <= border_off;
                    lib_mode_frame   <= lib_mode;
                    dither_en_frame  <= dither_en;
                end

                if (in_de_q) begin
                    ring_we    <= 1'b1;
                    ring_wbank <= wr_row;
                    ring_waddr <= wr_x;
                    ring_wdata <= {in_paper_q, rgb_in_q};
                    if (wr_x < 9'd511) begin
                        wr_x <= wr_x + 9'd1;
                    end
                end
            end

            if (de_fall_in) begin
                if (wr_x > 9'd0) begin
                    active_w_in <= wr_x;
                end
                wr_x          <= 9'd0;
                wr_row        <= wr_row + 2'd1;
                in_lines_done <= in_lines_done + 9'd1;
            end

            if (vbl_rise_in) begin
                wr_row <= 2'd0;
                wr_x   <= 9'd0;
                if (in_lines_done >= 9'd16) begin
                    active_h_in <= in_lines_done;
                    have_meas_h <= 1'b1;
                end else if (!have_meas_h) begin
                    active_h_in <= lib_mode ? 9'd288 : (border_off ? 9'd192 : 9'd240);
                end
                in_lines_done <= 9'd0;
            end else if (in_vbl_s && (in_lines_done == 9'd0)) begin
                if (geom_prev != {lib_mode_frame, border_off_frame}) begin
                    geom_prev   <= {lib_mode_frame, border_off_frame};
                    have_meas_h <= 1'b0;
                    active_w_in <= border_off_frame ? 9'd256 : 9'd320;
                    active_h_in <= lib_mode_frame ? 9'd288 : (border_off_frame ? 9'd192 : 9'd240);
                end
            end

            if (ce_28) begin
                hs_pending_28 <= 1'b0;
                vs_pending_28 <= 1'b0;
                if (hs_period_cnt < 12'd4095) begin
                    hs_period_cnt <= hs_period_cnt + 12'd1;
                end
            end

            if (hs_rise_in) begin
                hs_pending_28 <= 1'b1;
                if (hs_period_cnt >= 12'd672 && hs_period_cnt <= 12'd2048) begin
                    meas_line_28 <= hs_period_cnt;
                end
                hs_period_cnt <= 12'd0;
            end

            if (vs_rise_in) begin
                vs_pending_28 <= 1'b1;
            end

            // KB-239 2-frame slot switch sequencer
            if (want_2x == active_2x) begin
                switch_pending   <= 1'b0;
                slot_hold_frames <= 2'd0;
            end else if (!switch_pending) begin
                switch_pending   <= 1'b1;
                slot_hold_frames <= 2'd2;
            end else if (vs_rise_in) begin
                if (slot_hold_frames != 2'd0) begin
                    slot_hold_frames <= slot_hold_frames - 2'd1;
                end else begin
                    active_2x        <= want_2x;
                    switch_pending   <= 1'b0;
                    slot_hold_frames <= 2'd0;
                end
            end
        end
    end

    // ------------------------------------------------------------------------
    // 2. Output Rasterizer & 4-Line Ring Buffer Window Priming (28 MHz / ce_28)
    // ------------------------------------------------------------------------
    wire [9:0]  out_w         = active_2x ? {active_w_in, 1'b0} : {1'b0, active_w_in};
    wire [11:0] min_line_28   = {2'b00, out_w} + 12'd48;
    wire [11:0] raw_line_28   = active_2x ? {1'b0, meas_line_28[11:1]} : meas_line_28;
    wire [11:0] line_total_28 = (raw_line_28 >= min_line_28) ? raw_line_28 : min_line_28;

    /* verilator lint_off PROCASSINIT */
    reg [11:0] x_cnt            = 12'd0;
    reg        out_frame_active = 1'b0;
    reg        frame_started    = 1'b0;
    reg        vs_req           = 1'b0;
    reg        vs_armed         = 1'b0;
    reg [8:0]  out_row_idx      = 9'd0;
    reg        out_sub_row      = 1'b0;
    /* verilator lint_on PROCASSINIT */

    reg [24:0] s_top  [0:6];
    reg [24:0] s_mid  [0:6];
    reg [24:0] s_bot  [0:6];
    reg [23:0] vb_tap [0:6];

`ifndef SYNTHESIS
// synthesis translate_off
    integer si;
    initial begin
        for (si = 0; si < 7; si = si + 1) begin
            s_top[si]  = 25'd0;
            s_mid[si]  = 25'd0;
            s_bot[si]  = 25'd0;
            vb_tap[si] = 24'd0;
        end
    end
// synthesis translate_on
`endif

    wire [1:0] row_mid_bank = out_row_idx[1:0];
    wire [1:0] row_top_bank = (out_row_idx == 9'd0) ? out_row_idx[1:0] : (out_row_idx[1:0] - 2'd1);
    wire [1:0] row_bot_bank = (out_row_idx + 9'd1 >= active_h_in) ? out_row_idx[1:0] : (out_row_idx[1:0] + 2'd1);

    reg [24:0] col_top_rd, col_mid_rd, col_bot_rd;
    always @(*) begin
        case (row_top_bank)
            2'd0: col_top_rd = ring_q0;
            2'd1: col_top_rd = ring_q1;
            2'd2: col_top_rd = ring_q2;
            default: col_top_rd = ring_q3;
        endcase
        case (row_mid_bank)
            2'd0: col_mid_rd = ring_q0;
            2'd1: col_mid_rd = ring_q1;
            2'd2: col_mid_rd = ring_q2;
            default: col_mid_rd = ring_q3;
        endcase
        case (row_bot_bank)
            2'd0: col_bot_rd = ring_q0;
            2'd1: col_bot_rd = ring_q1;
            2'd2: col_bot_rd = ring_q2;
            default: col_bot_rd = ring_q3;
        endcase
    end

    /* verilator lint_off UNUSEDSIGNAL */
    wire [9:0] vb_col_r = {2'b0, col_top_rd[23:16]} + ({2'b0, col_mid_rd[23:16]} << 1) + {2'b0, col_bot_rd[23:16]} + 10'd2;
    wire [9:0] vb_col_g = {2'b0, col_top_rd[15:8]}  + ({2'b0, col_mid_rd[15:8]}  << 1) + {2'b0, col_bot_rd[15:8]}  + 10'd2;
    wire [9:0] vb_col_b = {2'b0, col_top_rd[7:0]}   + ({2'b0, col_mid_rd[7:0]}   << 1) + {2'b0, col_bot_rd[7:0]}   + 10'd2;
    /* verilator lint_on UNUSEDSIGNAL */
    wire [23:0] vb_col_rgb = {vb_col_r[9:2], vb_col_g[9:2], vb_col_b[9:2]};

    wire        p0_de_w    = out_frame_active && (x_cnt >= 12'd32) && (x_cnt < (12'd32 + {2'b0, out_w}));
    wire [9:0]  p0_x_w     = p0_de_w ? (x_cnt[9:0] - 10'd32) : 10'd0;
    wire [8:0]  p0_src_x_w = active_2x ? p0_x_w[9:1] : p0_x_w[8:0];
    wire        p0_sub_x_w = active_2x ? p0_x_w[0] : 1'b0;
    wire        p0_hs_w    = (x_cnt == 12'd16);
    wire        p0_vs_w    = vs_armed && (x_cnt == 12'd4);

    wire [8:0]  max_src_x  = (active_w_in > 9'd0) ? (active_w_in - 9'd1) : 9'd0;
    wire        hs_in_event = hs_pending_28 || hs_rise_in;
    wire        vs_in_event = vs_pending_28 || vs_rise_in;

    always @(posedge clk_56 or negedge reset_n) begin : blk_raster
        integer k;
        if (!reset_n) begin
            x_cnt            <= 12'd0;
            out_frame_active <= 1'b0;
            frame_started    <= 1'b0;
            vs_req           <= 1'b0;
            vs_armed         <= 1'b0;
            out_row_idx      <= 9'd0;
            out_sub_row      <= 1'b0;
            ring_raddr       <= 9'd0;
            for (k = 0; k < 7; k = k + 1) begin
                s_top[k]  <= 25'd0;
                s_mid[k]  <= 25'd0;
                s_bot[k]  <= 25'd0;
                vb_tap[k] <= 24'd0;
            end
        end else if (ce_28) begin
            if (vs_in_event) begin
                vs_req <= 1'b1;
            end

            if (in_lines_done == 9'd0 && !out_frame_active) begin
                frame_started <= 1'b0;
            end

            if (!out_frame_active && !vs_armed && !vs_req && !p0_vs_w && !p0_hs_w &&
                hs_in_event && (x_cnt > 12'd48) && (x_cnt < line_total_28 - 12'd48)) begin
                x_cnt <= 12'd0;
                if (in_lines_done >= 9'd2 && !frame_started) begin
                    out_frame_active <= 1'b1;
                    frame_started    <= 1'b1;
                    out_row_idx      <= 9'd0;
                    out_sub_row      <= 1'b0;
                end
            end else if (x_cnt + 12'd1 >= line_total_28) begin
                x_cnt <= 12'd0;
                if (out_frame_active) begin
                    if (active_2x) begin
                        if (!out_sub_row) begin
                            out_sub_row <= 1'b1;
                        end else begin
                            out_sub_row <= 1'b0;
                            if (out_row_idx + 9'd1 >= active_h_in) begin
                                out_frame_active <= 1'b0;
                            end else begin
                                out_row_idx <= out_row_idx + 9'd1;
                            end
                        end
                    end else begin
                        out_sub_row <= 1'b0;
                        if (out_row_idx + 9'd1 >= active_h_in) begin
                            out_frame_active <= 1'b0;
                        end else begin
                            out_row_idx <= out_row_idx + 9'd1;
                        end
                    end
                end else begin
                    if (vs_armed) begin
                        vs_armed <= 1'b0;
                    end
                    if ((vs_req || vs_in_event) && !vs_armed) begin
                        vs_armed <= 1'b1;
                        vs_req   <= 1'b0;
                    end else if (in_lines_done >= 9'd2 && !frame_started && !vs_armed && !vs_req) begin
                        out_frame_active <= 1'b1;
                        frame_started    <= 1'b1;
                        out_row_idx      <= 9'd0;
                        out_sub_row      <= 1'b0;
                    end
                end
            end else begin
                x_cnt <= x_cnt + 12'd1;
                if (p0_vs_w) begin
                    vs_armed <= 1'b0;
                end
            end

            // Ring buffer read prefetch & 7-tap window shift
            if (x_cnt == 12'd24) begin
                ring_raddr <= 9'd0;
            end else if (x_cnt == 12'd26) begin
                for (k = 0; k < 7; k = k + 1) begin
                    s_top[k]  <= col_top_rd;
                    s_mid[k]  <= col_mid_rd;
                    s_bot[k]  <= col_bot_rd;
                    vb_tap[k] <= vb_col_rgb;
                end
                ring_raddr <= clamp_src_x(10'd1, max_src_x);
            end else if (x_cnt == 12'd28) begin
                for (k = 0; k < 6; k = k + 1) begin
                    s_top[k]  <= s_top[k + 1];
                    s_mid[k]  <= s_mid[k + 1];
                    s_bot[k]  <= s_bot[k + 1];
                    vb_tap[k] <= vb_tap[k + 1];
                end
                s_top[6]  <= col_top_rd;
                s_mid[6]  <= col_mid_rd;
                s_bot[6]  <= col_bot_rd;
                vb_tap[6] <= vb_col_rgb;
                ring_raddr <= clamp_src_x(10'd2, max_src_x);
            end else if (x_cnt == 12'd30) begin
                for (k = 0; k < 6; k = k + 1) begin
                    s_top[k]  <= s_top[k + 1];
                    s_mid[k]  <= s_mid[k + 1];
                    s_bot[k]  <= s_bot[k + 1];
                    vb_tap[k] <= vb_tap[k + 1];
                end
                s_top[6]  <= col_top_rd;
                s_mid[6]  <= col_mid_rd;
                s_bot[6]  <= col_bot_rd;
                vb_tap[6] <= vb_col_rgb;
                ring_raddr <= clamp_src_x(10'd3, max_src_x);
            end else if (p0_de_w) begin
                if (!active_2x || !p0_sub_x_w) begin
                    for (k = 0; k < 6; k = k + 1) begin
                        s_top[k]  <= s_top[k + 1];
                        s_mid[k]  <= s_mid[k + 1];
                        s_bot[k]  <= s_bot[k + 1];
                        vb_tap[k] <= vb_tap[k + 1];
                    end
                    s_top[6]  <= col_top_rd;
                    s_mid[6]  <= col_mid_rd;
                    s_bot[6]  <= col_bot_rd;
                    vb_tap[6] <= vb_col_rgb;
                end
                ring_raddr <= clamp_src_x({1'b0, p0_src_x_w} + 10'd4, max_src_x);
            end
        end
    end

    // ------------------------------------------------------------------------
    // 3. Stage S0 Metadata & Combinational 3x3 / 7x3 Pre-Compute
    // ------------------------------------------------------------------------
    /* verilator lint_off PROCASSINIT */
    reg        p_de_s0    = 1'b0, p_de_s1    = 1'b0, p_de_s2    = 1'b0, p_de_s3    = 1'b0, p_de_s4    = 1'b0, p_de_s5    = 1'b0;
    reg        p_hs_s0    = 1'b0, p_hs_s1    = 1'b0, p_hs_s2    = 1'b0, p_hs_s3    = 1'b0, p_hs_s4    = 1'b0, p_hs_s5    = 1'b0;
    reg        p_vs_s0    = 1'b0, p_vs_s1    = 1'b0, p_vs_s2    = 1'b0, p_vs_s3    = 1'b0, p_vs_s4    = 1'b0, p_vs_s5    = 1'b0;
    reg        p_frm_s0   = 1'b0, p_frm_s1   = 1'b0, p_frm_s2   = 1'b0, p_frm_s3   = 1'b0, p_frm_s4   = 1'b0, p_frm_s5   = 1'b0;
    reg        p_paper_s1 = 1'b0, p_paper_s2 = 1'b0, p_paper_s3 = 1'b0, p_paper_s4 = 1'b0;
    reg        p_subx_s0  = 1'b0, p_subx_s1  = 1'b0, p_subx_s2  = 1'b0, p_subx_s3  = 1'b0, p_subx_s4  = 1'b0, p_subx_s5  = 1'b0;
    reg        p_suby_s0  = 1'b0, p_suby_s1  = 1'b0, p_suby_s2  = 1'b0, p_suby_s3  = 1'b0, p_suby_s4  = 1'b0, p_suby_s5  = 1'b0;
    reg [1:0]  p_dx_s0    = 2'd0, p_dx_s1    = 2'd0, p_dx_s2    = 2'd0, p_dx_s3    = 2'd0, p_dx_s4    = 2'd0, p_dx_s5    = 2'd0;
    reg [1:0]  p_dy_s0    = 2'd0, p_dy_s1    = 2'd0, p_dy_s2    = 2'd0, p_dy_s3    = 2'd0, p_dy_s4    = 2'd0, p_dy_s5    = 2'd0;
    reg [8:0]  p_srcx_s0  = 9'd0, p_srcx_s1  = 9'd0, p_srcx_s2  = 9'd0, p_srcx_s3  = 9'd0;
    /* verilator lint_on PROCASSINIT */

    // 3x3 neighborhood RGB wires (A..I) + 5-tap middle row (D2, F2)
    wire [23:0] pxA  = s_top[2][23:0];
    wire [23:0] pxB  = s_top[3][23:0];
    wire [23:0] pxC  = s_top[4][23:0];
    wire [23:0] pxD2 = s_mid[1][23:0];
    wire [23:0] pxD  = s_mid[2][23:0];
    wire [23:0] pxE  = s_mid[3][23:0];
    wire [23:0] pxF  = s_mid[4][23:0];
    wire [23:0] pxF2 = s_mid[5][23:0];
    wire [23:0] pxG  = s_bot[2][23:0];
    wire [23:0] pxH  = s_bot[3][23:0];
    wire [23:0] pxI  = s_bot[4][23:0];
    wire        pxE_paper = s_mid[3][24];

    // Mode 1: Soft CRT 3-tap [1,6,1]/8 H+V
    /* verilator lint_off UNUSEDSIGNAL */
    wire [10:0] sh_t_r = {3'b0, pxA[23:16]} + ({3'b0, pxB[23:16]} << 2) + ({3'b0, pxB[23:16]} << 1) + {3'b0, pxC[23:16]} + 11'd4;
    wire [10:0] sh_t_g = {3'b0, pxA[15:8]}  + ({3'b0, pxB[15:8]}  << 2) + ({3'b0, pxB[15:8]}  << 1) + {3'b0, pxC[15:8]}  + 11'd4;
    wire [10:0] sh_t_b = {3'b0, pxA[7:0]}   + ({3'b0, pxB[7:0]}   << 2) + ({3'b0, pxB[7:0]}   << 1) + {3'b0, pxC[7:0]}   + 11'd4;
    wire [10:0] sh_m_r = {3'b0, pxD[23:16]} + ({3'b0, pxE[23:16]} << 2) + ({3'b0, pxE[23:16]} << 1) + {3'b0, pxF[23:16]} + 11'd4;
    wire [10:0] sh_m_g = {3'b0, pxD[15:8]}  + ({3'b0, pxE[15:8]}  << 2) + ({3'b0, pxE[15:8]}  << 1) + {3'b0, pxF[15:8]}  + 11'd4;
    wire [10:0] sh_m_b = {3'b0, pxD[7:0]}   + ({3'b0, pxE[7:0]}   << 2) + ({3'b0, pxE[7:0]}   << 1) + {3'b0, pxF[7:0]}   + 11'd4;
    wire [10:0] sh_b_r = {3'b0, pxG[23:16]} + ({3'b0, pxH[23:16]} << 2) + ({3'b0, pxH[23:16]} << 1) + {3'b0, pxI[23:16]} + 11'd4;
    wire [10:0] sh_b_g = {3'b0, pxG[15:8]}  + ({3'b0, pxH[15:8]}  << 2) + ({3'b0, pxH[15:8]}  << 1) + {3'b0, pxI[15:8]}  + 11'd4;
    wire [10:0] sh_b_b = {3'b0, pxG[7:0]}   + ({3'b0, pxH[7:0]}   << 2) + ({3'b0, pxH[7:0]}   << 1) + {3'b0, pxI[7:0]}   + 11'd4;

    wire [10:0] sv_r = {3'b0, sh_t_r[10:3]} + ({3'b0, sh_m_r[10:3]} << 2) + ({3'b0, sh_m_r[10:3]} << 1) + {3'b0, sh_b_r[10:3]} + 11'd4;
    wire [10:0] sv_g = {3'b0, sh_t_g[10:3]} + ({3'b0, sh_m_g[10:3]} << 2) + ({3'b0, sh_m_g[10:3]} << 1) + {3'b0, sh_b_g[10:3]} + 11'd4;
    wire [10:0] sv_b = {3'b0, sh_t_b[10:3]} + ({3'b0, sh_m_b[10:3]} << 2) + ({3'b0, sh_m_b[10:3]} << 1) + {3'b0, sh_b_b[10:3]} + 11'd4;
    /* verilator lint_on UNUSEDSIGNAL */
    wire [23:0] soft_rgb_w = {sv_r[10:3], sv_g[10:3], sv_b[10:3]};

    // Mode 4: Smart Dedither (mdapt-Lite) with opposite-diagonal partner & 5-tap vbar guard
    wire has_diag_chk = ((pxA == pxE) && (pxC == pxE)) || ((pxC == pxE) && (pxI == pxE)) ||
                        ((pxI == pxE) && (pxG == pxE)) || ((pxG == pxE) && (pxA == pxE));
    wire dedith_chk = (pxB == pxH) && (pxD == pxF) && (pxB == pxD) && (pxB != pxE) && has_diag_chk;
    wire dedith_vbar = (pxD == pxF) && (pxD != pxE) && (pxB == pxE) && (pxH == pxE) && ((pxD2 == pxE) || (pxF2 == pxE));
    wire [23:0] dedither_rgb_w = dedith_chk  ? blend_50_50(pxE, pxB) :
                                 dedith_vbar ? blend_50_50(pxE, pxD) : pxE;

    // 2D Bloom [1,2,1]/4 x [1,2,3,4,3,2,1]/16
    /* verilator lint_off UNUSEDSIGNAL */
    wire [11:0] bl_r = {4'b0, vb_tap[0][23:16]} + ({4'b0, vb_tap[1][23:16]} << 1) +
                       ({4'b0, vb_tap[2][23:16]} * 12'd3) + ({4'b0, vb_tap[3][23:16]} << 2) +
                       ({4'b0, vb_tap[4][23:16]} * 12'd3) + ({4'b0, vb_tap[5][23:16]} << 1) +
                       {4'b0, vb_tap[6][23:16]} + 12'd8;
    wire [11:0] bl_g = {4'b0, vb_tap[0][15:8]} + ({4'b0, vb_tap[1][15:8]} << 1) +
                       ({4'b0, vb_tap[2][15:8]} * 12'd3) + ({4'b0, vb_tap[3][15:8]} << 2) +
                       ({4'b0, vb_tap[4][15:8]} * 12'd3) + ({4'b0, vb_tap[5][15:8]} << 1) +
                       {4'b0, vb_tap[6][15:8]} + 12'd8;
    wire [11:0] bl_b = {4'b0, vb_tap[0][7:0]} + ({4'b0, vb_tap[1][7:0]} << 1) +
                       ({4'b0, vb_tap[2][7:0]} * 12'd3) + ({4'b0, vb_tap[3][7:0]} << 2) +
                       ({4'b0, vb_tap[4][7:0]} * 12'd3) + ({4'b0, vb_tap[5][7:0]} << 1) +
                       {4'b0, vb_tap[6][7:0]} + 12'd8;
    /* verilator lint_on UNUSEDSIGNAL */
    wire [23:0] bloom2d_rgb_w = {bl_r[11:4], bl_g[11:4], bl_b[11:4]};

    // Mode 13: MMPX 2x Crisp (exact palette 2x2 subpixels + corner/box preservation guards)
    wire mmpx_diff = (pxB != pxH) && (pxD != pxF);
    wire [23:0] mmpx_J = (mmpx_diff && (pxD == pxB) && !(pxA == pxD && pxB == pxC && pxD == pxG && pxE == pxF && pxE == pxH) && (pxE != pxA || pxE != pxI)) ? pxD : pxE;
    wire [23:0] mmpx_K = (mmpx_diff && (pxB == pxF) && !(pxC == pxB && pxB == pxA && pxF == pxI && pxE == pxD && pxE == pxH) && (pxE != pxC || pxE != pxG)) ? pxF : pxE;
    wire [23:0] mmpx_L = (mmpx_diff && (pxD == pxH) && !(pxG == pxD && pxH == pxI && pxD == pxA && pxE == pxF && pxE == pxB) && (pxE != pxG || pxE != pxC)) ? pxD : pxE;
    wire [23:0] mmpx_M = (mmpx_diff && (pxF == pxH) && !(pxI == pxF && pxH == pxG && pxF == pxC && pxE == pxD && pxE == pxB) && (pxE != pxI || pxE != pxA)) ? pxF : pxE;
    wire [23:0] mmpx_rgb_w = p_suby_s0 ? (p_subx_s0 ? mmpx_M : mmpx_L) : (p_subx_s0 ? mmpx_K : mmpx_J);

    // Mode 14: SuperEagle 2x (50/50 & 75/25 smooth diagonal edge rounding)
    wire [23:0] se_J = ((pxD == pxB) && (pxD != pxF) && (pxD != pxH)) ? ((pxE == pxA) ? blend_75_25(pxE, pxD) : blend_50_50(pxE, pxD)) :
                       ((pxC == pxE) && (pxB == pxD) && (pxB != pxE)) ? blend_50_50(pxE, pxB) :
                       ((pxB == pxD) && (pxB != pxE) && (pxA == pxE)) ? blend_75_25(pxE, pxB) : pxE;
    wire [23:0] se_K = ((pxB == pxF) && (pxF != pxD) && (pxB != pxH)) ? ((pxE == pxC) ? blend_75_25(pxE, pxF) : blend_50_50(pxE, pxF)) :
                       ((pxA == pxE) && (pxB == pxF) && (pxB != pxE)) ? blend_50_50(pxE, pxB) :
                       ((pxB == pxF) && (pxB != pxE) && (pxC == pxE)) ? blend_75_25(pxE, pxB) : pxE;
    wire [23:0] se_L = ((pxD == pxH) && (pxD != pxF) && (pxH != pxB)) ? ((pxE == pxG) ? blend_75_25(pxE, pxD) : blend_50_50(pxE, pxD)) :
                       ((pxI == pxE) && (pxD == pxH) && (pxD != pxE)) ? blend_50_50(pxE, pxD) :
                       ((pxD == pxH) && (pxD != pxE) && (pxG == pxE)) ? blend_75_25(pxE, pxD) : pxE;
    wire [23:0] se_M = ((pxF == pxH) && (pxF != pxD) && (pxH != pxB)) ? ((pxE == pxI) ? blend_75_25(pxE, pxF) : blend_50_50(pxE, pxF)) :
                       ((pxG == pxE) && (pxF == pxH) && (pxF != pxE)) ? blend_50_50(pxE, pxF) :
                       ((pxF == pxH) && (pxF != pxE) && (pxI == pxE)) ? blend_75_25(pxE, pxF) : pxE;
    wire [23:0] se_rgb_w = p_suby_s0 ? (p_subx_s0 ? se_M : se_L) : (p_subx_s0 ? se_K : se_J);

    // ------------------------------------------------------------------------
    // 4. Shared 3-Bank 256x192x10b Temporal Framebuffer (48 M10Ks exact!)
    // ------------------------------------------------------------------------
    (* ramstyle = "M10K, no_rw_check" *) reg [9:0] tfb_b0 [0:16383];
    (* ramstyle = "M10K, no_rw_check" *) reg [9:0] tfb_b1 [0:16383];
    (* ramstyle = "M10K, no_rw_check" *) reg [9:0] tfb_b2 [0:16383];

`ifndef SYNTHESIS
// synthesis translate_off
    integer tfb_i;
    initial begin
        for (tfb_i = 0; tfb_i < 16384; tfb_i = tfb_i + 1) begin
            tfb_b0[tfb_i] = 10'd0;
            tfb_b1[tfb_i] = 10'd0;
            tfb_b2[tfb_i] = 10'd0;
        end
    end
// synthesis translate_on
`endif

    /* verilator lint_off PROCASSINIT */
    reg [15:0] paper_addr  = 16'd0;
    reg [9:0]  tfb_q0 = 10'd0, tfb_q1 = 10'd0, tfb_q2 = 10'd0;
    reg [1:0]  tfb_bank_s1 = 2'd0;
    reg [13:0] tfb_addr_s1 = 14'd0;
    reg        tfb_hit_s1  = 1'b0;
    reg [9:0]  tfb_prev_s2 = 10'd0, tfb_prev_s3 = 10'd0, tfb_prev_s4 = 10'd0;
    reg [9:0]  tfb_new_s2  = 10'd0, tfb_new_s3  = 10'd0, tfb_new_s4  = 10'd0;
    /* verilator lint_on PROCASSINIT */

    wire [9:0]  tfb_prev_mux = (tfb_bank_s1 == 2'd0) ? tfb_q0 :
                               (tfb_bank_s1 == 2'd1) ? tfb_q1 : tfb_q2;

    // 10-bit BT.601 luma for P39 Motion Trail (2R + 5G + B) >> 1 = 0..1020
    /* verilator lint_off UNUSEDSIGNAL */
    wire [10:0] y10_sum_s0 = ({3'b0, pxE[23:16]} << 1) + ({3'b0, pxE[15:8]} << 2) + {3'b0, pxE[15:8]} + {3'b0, pxE[7:0]};
    wire [10:0] y10_blm_s0 = ({3'b0, bloom2d_rgb_w[23:16]} << 1) + ({3'b0, bloom2d_rgb_w[15:8]} << 2) + {3'b0, bloom2d_rgb_w[15:8]} + {3'b0, bloom2d_rgb_w[7:0]};
    /* verilator lint_on UNUSEDSIGNAL */

    /* verilator lint_off PROCASSINIT */
    reg [9:0]  y10_s1      = 10'd0;
    reg [7:0]  y8_bloom_s1 = 8'd0;
    reg [23:0] e_s1 = 24'd0, e_s2 = 24'd0, e_s3 = 24'd0, e_s4 = 24'd0, e_s5 = 24'd0;
    reg [23:0] blm_s1 = 24'd0, blm_s2 = 24'd0, blm_s3 = 24'd0, blm_s4 = 24'd0;
    reg [23:0] aux_s1 = 24'd0, aux_s2 = 24'd0, aux_s3 = 24'd0, aux_s4 = 24'd0;
    reg [7:0]  y8_s2 = 8'd0, y8_s3 = 8'd0;
    reg [7:0]  yb_s2 = 8'd0, yb_s3 = 8'd0;
    /* verilator lint_on PROCASSINIT */

    // P39 Motion Trail decay: old * 13 / 16
    /* verilator lint_off UNUSEDSIGNAL */
    wire [13:0] p39_mul     = ({4'b0, tfb_prev_mux} << 3) + ({4'b0, tfb_prev_mux} << 2) + {4'b0, tfb_prev_mux};
    /* verilator lint_on UNUSEDSIGNAL */
    wire [9:0]  p39_decayed = p39_mul[13:4];
    wire [9:0]  p39_next    = (y10_s1 > p39_decayed) ? y10_s1 : p39_decayed;
    wire [9:0]  rgb343_cur  = {e_s1[23:21], e_s1[15:12], e_s1[7:5]};
    wire [9:0]  tfb_wdata_w = (eff_mode == 4'd8) ? p39_next : rgb343_cur;
    wire        tfb_we_w    = !ce_28 ? 1'b0 : (tfb_hit_s1 && (eff_mode == 4'd5 || eff_mode == 4'd8 || eff_mode == 4'd11));

    // Read on Phase 0 (ce_28 == 0 -> S1), Write on Phase 1 (ce_28 == 1 -> S2)
    always @(posedge clk_56) begin
        if (!ce_28) begin
            tfb_q0 <= tfb_b0[paper_addr[13:0]];
            tfb_q1 <= tfb_b1[paper_addr[13:0]];
            tfb_q2 <= tfb_b2[paper_addr[13:0]];
        end
        if (tfb_we_w) begin
            case (tfb_bank_s1)
                2'd0: tfb_b0[tfb_addr_s1] <= tfb_wdata_w;
                2'd1: tfb_b1[tfb_addr_s1] <= tfb_wdata_w;
                2'd2: tfb_b2[tfb_addr_s1] <= tfb_wdata_w;
                default: ;
            endcase
        end
    end

    // ------------------------------------------------------------------------
    // 5. Shared Phosphor Curve LUT ROM (1024 x 24b M10K) & PAL Chroma Delay RAM
    // ------------------------------------------------------------------------
    (* ramstyle = "M10K" *) reg [23:0] phosphor_lut [0:1023];
    integer li;
    integer core_boost, tmp_g, tmp_b;
    reg [7:0] lr, lg, lb;
    initial begin
        for (li = 0; li < 256; li = li + 1) begin
            // Bank 0: P31 / P39 Green
            core_boost = (li > 176) ? ((li - 176) * 2) : 0;
            lr = (li == 0) ? 8'd0 : ((core_boost > 180) ? 8'd180 : core_boost[7:0]);
            lg = (li == 0) ? 8'd4 : ((li + 12 > 255) ? 8'd255 : (li[7:0] + 8'd12));
            tmp_b = (li >> 2) + core_boost;
            lb = (li == 0) ? 8'd1 : ((tmp_b > 200) ? 8'd200 : tmp_b[7:0]);
            phosphor_lut[li] = {lr, lg, lb};

            // Bank 1: P3 Amber
            core_boost = (li > 184) ? ((li - 184) * 2) : 0;
            lr = (li == 0) ? 8'd5 : ((li + 10 > 255) ? 8'd255 : (li[7:0] + 8'd10));
            tmp_g = ((li * 136) >> 8) + (core_boost >> 1);
            lg = (li == 0) ? 8'd2 : ((tmp_g > 224) ? 8'd224 : tmp_g[7:0]);
            lb = (li == 0) ? 8'd0 : ((core_boost > 140) ? 8'd140 : core_boost[7:0]);
            phosphor_lut[256 + li] = {lr, lg, lb};

            // Bank 2: Vector / VFD Cyan
            core_boost = (li > 168) ? ((li - 168) * 2) : 0;
            lr = (li == 0) ? 8'd0 : ((core_boost > 200) ? 8'd200 : core_boost[7:0]);
            tmp_g = ((li * 224) >> 8) + (core_boost >> 2);
            lg = (li == 0) ? 8'd2 : ((tmp_g > 255) ? 8'd255 : tmp_g[7:0]);
            lb = (li == 0) ? 8'd4 : ((li + 8 > 255) ? 8'd255 : (li[7:0] + 8'd8));
            phosphor_lut[512 + li] = {lr, lg, lb};

            // Bank 3: Warm Sepia
            lr = (li == 0) ? 8'd6 : ((li + 8 > 255) ? 8'd255 : (li[7:0] + 8'd8));
            tmp_g = ((li * 220) >> 8) + 4;
            lg = (li == 0) ? 8'd4 : ((tmp_g > 235) ? 8'd235 : tmp_g[7:0]);
            tmp_b = (li * 176) >> 8;
            lb = (li == 0) ? 8'd2 : ((tmp_b > 200) ? 8'd200 : tmp_b[7:0]);
            phosphor_lut[768 + li] = {lr, lg, lb};
        end
    end

    // 1-line PAL Chroma Delay RAM (512 x 16b M10K)
    (* ramstyle = "M10K, no_rw_check" *) reg [15:0] pal_uv_ram [0:511];
`ifndef SYNTHESIS
// synthesis translate_off
    integer pali;
    initial begin
        for (pali = 0; pali < 512; pali = pali + 1) begin
            pal_uv_ram[pali] = 16'd0;
        end
    end
// synthesis translate_on
`endif

    /* verilator lint_off PROCASSINIT */
    reg [15:0] pal_uv_q   = 16'd0;
    reg [23:0] lut_q_s4   = 24'd0;
    /* verilator lint_on PROCASSINIT */

    // ------------------------------------------------------------------------
    // 6. Cyclone V DSP Blocks (4 Blocks in Three-9x9 Mode, ZERO Async Reset!)
    // ------------------------------------------------------------------------
    // Group 1 (3 DSPs): 3x3 RGB Matrix / BT.601 YUV Transform
    /* verilator lint_off PROCASSINIT */
    reg signed [8:0] d1_ir = 9'sd0, d1_ig = 9'sd0, d1_ib = 9'sd0;
    reg signed [8:0] c_r0  = 9'sd0, c_r1  = 9'sd0, c_r2  = 9'sd0;
    reg signed [8:0] c_g0  = 9'sd0, c_g1  = 9'sd0, c_g2  = 9'sd0;
    reg signed [8:0] c_b0  = 9'sd0, c_b1  = 9'sd0, c_b2  = 9'sd0;
    (* multstyle = "dsp" *) reg signed [17:0] m_r0 = 18'sd0, m_r1 = 18'sd0, m_r2 = 18'sd0;
    (* multstyle = "dsp" *) reg signed [17:0] m_g0 = 18'sd0, m_g1 = 18'sd0, m_g2 = 18'sd0;
    (* multstyle = "dsp" *) reg signed [17:0] m_b0 = 18'sd0, m_b1 = 18'sd0, m_b2 = 18'sd0;
    reg signed [19:0] sum_r = 20'sd0, sum_g = 20'sd0, sum_b = 20'sd0;

    // Group 2 (1 DSP): RGB Bloom / Adaptive CRT Scanline + Aperture Mask Gain
    reg signed [8:0] d2_ir = 9'sd0, d2_ig = 9'sd0, d2_ib = 9'sd0;
    reg signed [8:0] d2_kr = 9'sd0, d2_kg = 9'sd0, d2_kb = 9'sd0;
    (* multstyle = "dsp" *) reg signed [17:0] g_mr = 18'sd0, g_mg = 18'sd0, g_mb = 18'sd0;
    /* verilator lint_on PROCASSINIT */

    // Group 1 inputs (S0 -> S1 on ce_28 == 0)
    wire [23:0] d1_src_rgb = (eff_mode == 4'd1) ? soft_rgb_w : pxE;
    reg signed [8:0] c_r0_n, c_r1_n, c_r2_n, c_g0_n, c_g1_n, c_g2_n, c_b0_n, c_b1_n, c_b2_n;
    always @(*) begin
        case (eff_mode)
            4'd1: begin // Soft CRT warm phosphor
                c_r0_n = 9'sd136; c_r1_n = 9'sd4;   c_r2_n = 9'sd0;
                c_g0_n = 9'sd0;   c_g1_n = 9'sd128; c_g2_n = 9'sd4;
                c_b0_n = -9'sd4;  c_b1_n = 9'sd6;   c_b2_n = 9'sd118;
            end
            4'd2: begin // Calibrated PVM D65 studio matrix
                c_r0_n = 9'sd142; c_r1_n = -9'sd10; c_r2_n = -9'sd4;
                c_g0_n = -9'sd4;  c_g1_n = 9'sd136; c_g2_n = -9'sd4;
                c_b0_n = -9'sd4;  c_b1_n = 9'sd4;   c_b2_n = 9'sd128;
            end
            4'd3: begin // 1980s PAL RF BT.601 YUV
                c_r0_n = 9'sd38;  c_r1_n = 9'sd75;  c_r2_n = 9'sd15;
                c_g0_n = -9'sd22; c_g1_n = -9'sd42; c_g2_n = 9'sd64;
                c_b0_n = 9'sd64;  c_b1_n = -9'sd54; c_b2_n = -9'sd10;
            end
            4'd11: begin // Handheld LCD warm portable matrix
                c_r0_n = 9'sd116; c_r1_n = 9'sd14;  c_r2_n = 9'sd4;
                c_g0_n = 9'sd10;  c_g1_n = 9'sd112; c_g2_n = 9'sd10;
                c_b0_n = 9'sd6;   c_b1_n = 9'sd14;  c_b2_n = 9'sd100;
            end
            default: begin // Identity
                c_r0_n = 9'sd128; c_r1_n = 9'sd0;   c_r2_n = 9'sd0;
                c_g0_n = 9'sd0;   c_g1_n = 9'sd128; c_g2_n = 9'sd0;
                c_b0_n = 9'sd0;   c_b1_n = 9'sd0;   c_b2_n = 9'sd128;
            end
        endcase
    end

    // Phosphor LUT address (S2 -> S3)
    reg [1:0] lut_bank_s2;
    reg [7:0] lut_lvl_s2;
    wire [9:0] p39_lvl_full = {2'b0, tfb_new_s2[9:2]} + {3'b0, yb_s2[7:1]};
    wire [9:0] std_gl_full  = ({2'b0, y8_s2} >> 1) + ({2'b0, yb_s2} >> 1) + ({2'b0, yb_s2} >> 2);
    wire [7:0] std_gl_lvl   = (y8_s2 > sat8_u(std_gl_full)) ? y8_s2 : sat8_u(std_gl_full);
    wire [7:0] vec_gl_lvl   = sat8_u({2'b0, y8_s2} + {2'b0, yb_s2});
    always @(*) begin
        case (eff_mode)
            4'd7:  begin lut_bank_s2 = 2'd0; lut_lvl_s2 = std_gl_lvl; end
            4'd8:  begin lut_bank_s2 = 2'd0; lut_lvl_s2 = p_paper_s2 ? sat8_u(p39_lvl_full) : std_gl_lvl; end
            4'd9:  begin lut_bank_s2 = 2'd1; lut_lvl_s2 = std_gl_lvl; end
            4'd10: begin lut_bank_s2 = 2'd2; lut_lvl_s2 = (y8_s2 < 8'd16 && yb_s2 < 8'd24) ? 8'd0 : vec_gl_lvl; end
            4'd12: begin lut_bank_s2 = 2'd3; lut_lvl_s2 = std_gl_lvl; end
            default: begin lut_bank_s2 = 2'd0; lut_lvl_s2 = 8'd0; end
        endcase
    end

    // DSP Group 2 input prep (S1 -> S2 on ce_28 == 1)
    /* verilator lint_off UNUSEDSIGNAL */
    wire [10:0] crt_y_sum = ({3'b0, blm_s1[23:16]} << 1) + ({3'b0, blm_s1[15:8]} << 2) + {3'b0, blm_s1[15:8]} + {3'b0, blm_s1[7:0]};
    /* verilator lint_on UNUSEDSIGNAL */
    wire [7:0]  crt_y8     = crt_y_sum[10:3];
    wire [8:0]  crt_base_g = p_suby_s1 ? (9'd36 + {3'b0, crt_y8[7:2]}) : 9'd128;
    // Subtle Trinitron aperture mask (+/- ~8%) on Adaptive CRT 2x
    wire signed [8:0] mask_dr = p_subx_s1 ? -9'sd8 : 9'sd10;
    wire signed [8:0] mask_dg = 9'sd4;
    wire signed [8:0] mask_db = p_subx_s1 ? 9'sd10 : -9'sd8;

    wire [23:0] d2_src_rgb = (eff_mode == 4'd15) ? {sat8_u({2'b0, e_s1[23:16]} + {3'b0, blm_s1[23:17]}),
                                                    sat8_u({2'b0, e_s1[15:8]}  + {3'b0, blm_s1[15:9]}),
                                                    sat8_u({2'b0, e_s1[7:0]}   + {3'b0, blm_s1[7:1]})} :
                                                   blm_s1;
    wire signed [8:0] d2_kr_n = (eff_mode == 4'd15) ? ($signed(crt_base_g) + mask_dr) : 9'sd84;
    wire signed [8:0] d2_kg_n = (eff_mode == 4'd15) ? ($signed(crt_base_g) + mask_dg) : 9'sd84;
    wire signed [8:0] d2_kb_n = (eff_mode == 4'd15) ? ($signed(crt_base_g) + mask_db) : 9'sd84;

    // Synchronous DSP & RAM block (ZERO async reset per KB-147)
    always @(posedge clk_56) begin
        // DSP Group 1
        d1_ir <= $signed({1'b0, d1_src_rgb[23:16]});
        d1_ig <= $signed({1'b0, d1_src_rgb[15:8]});
        d1_ib <= $signed({1'b0, d1_src_rgb[7:0]});
        c_r0  <= c_r0_n; c_r1 <= c_r1_n; c_r2 <= c_r2_n;
        c_g0  <= c_g0_n; c_g1 <= c_g1_n; c_g2 <= c_g2_n;
        c_b0  <= c_b0_n; c_b1 <= c_b1_n; c_b2 <= c_b2_n;

        m_r0 <= d1_ir * c_r0; m_r1 <= d1_ig * c_r1; m_r2 <= d1_ib * c_r2;
        m_g0 <= d1_ir * c_g0; m_g1 <= d1_ig * c_g1; m_g2 <= d1_ib * c_g2;
        m_b0 <= d1_ir * c_b0; m_b1 <= d1_ig * c_b1; m_b2 <= d1_ib * c_b2;

        sum_r <= {{2{m_r0[17]}}, m_r0} + {{2{m_r1[17]}}, m_r1} + {{2{m_r2[17]}}, m_r2};
        sum_g <= {{2{m_g0[17]}}, m_g0} + {{2{m_g1[17]}}, m_g1} + {{2{m_g2[17]}}, m_g2};
        sum_b <= {{2{m_b0[17]}}, m_b0} + {{2{m_b1[17]}}, m_b1} + {{2{m_b2[17]}}, m_b2};

        // DSP Group 2
        d2_ir <= $signed({1'b0, d2_src_rgb[23:16]});
        d2_ig <= $signed({1'b0, d2_src_rgb[15:8]});
        d2_ib <= $signed({1'b0, d2_src_rgb[7:0]});
        d2_kr <= d2_kr_n;
        d2_kg <= d2_kg_n;
        d2_kb <= d2_kb_n;

        g_mr <= d2_ir * d2_kr;
        g_mg <= d2_ig * d2_kg;
        g_mb <= d2_ib * d2_kb;

        // Phosphor Curve LUT read
        lut_q_s4 <= phosphor_lut[{lut_bank_s2, lut_lvl_s2}];

        // PAL Chroma Delay Line read (S2) & write (S3 -> S4 on ce_28 == 1)
        pal_uv_q <= pal_uv_ram[p_srcx_s1];
        if (ce_28 && p_de_s3 && (eff_mode == 4'd3)) begin
            pal_uv_ram[p_srcx_s3] <= {sum_g[14:7], sum_b[14:7]};
        end
    end

    // ------------------------------------------------------------------------
    // 7. Mode Post-Processing, PAL Reconstruction, & Bayer 4x4 Dither (S3..Out)
    // ------------------------------------------------------------------------
    /* verilator lint_off UNUSEDSIGNAL */
    wire [7:0] mat_r_s4 = clamp8_s(sum_r[19:7]);
    wire [7:0] mat_g_s4 = clamp8_s(sum_g[19:7]);
    wire [7:0] mat_b_s4 = clamp8_s(sum_b[19:7]);
    wire [7:0] d2_r_s4  = clamp8_s({{2{g_mr[17]}}, g_mr[17:7]});
    wire [7:0] d2_g_s4  = clamp8_s({{2{g_mg[17]}}, g_mg[17:7]});
    wire [7:0] d2_b_s4  = clamp8_s({{2{g_mb[17]}}, g_mb[17:7]});
    /* verilator lint_on UNUSEDSIGNAL */

    /* verilator lint_off PROCASSINIT */
    reg [23:0] mat_s4     = 24'd0;
    reg [23:0] d2_s4      = 24'd0;
    reg [7:0]  pal_y_s4   = 8'd0;
    reg signed [7:0] pal_u_s4 = 8'sd0, pal_v_s4 = 8'sd0;
    reg [7:0]  pal_y_d1 = 8'd0, pal_y_d2 = 8'd0;
    reg signed [7:0] pal_u_d1 = 8'sd0, pal_v_d1 = 8'sd0;
    reg [23:0] mode_rgb_s5 = 24'd0;
    /* verilator lint_on PROCASSINIT */

    // PAL YUV reconstruction (S4 -> S5)
    wire signed [8:0] pal_u_avg = ($signed({pal_u_s4[7], pal_u_s4}) + $signed({pal_u_d1[7], pal_u_d1}) + 9'sd1) >>> 1;
    wire signed [8:0] pal_v_avg = ($signed({pal_v_s4[7], pal_v_s4}) + $signed({pal_v_d1[7], pal_v_d1}) + 9'sd1) >>> 1;
    wire [9:0] pal_y_soft = {2'b0, pal_y_d1} + ({2'b0, pal_y_s4} << 1) + {2'b0, pal_y_d2} + 10'd2;
    wire signed [12:0] pal_ys = $signed({5'b0, pal_y_soft[9:2]});
    wire signed [12:0] pal_us = {{4{pal_u_avg[8]}}, pal_u_avg};
    wire signed [12:0] pal_vs = {{4{pal_v_avg[8]}}, pal_v_avg};
    wire signed [12:0] pal_r_rec = pal_ys + pal_vs + (pal_vs >>> 2) + (pal_vs >>> 3);
    wire signed [12:0] pal_g_rec = pal_ys - (pal_us >>> 2) - (pal_us >>> 3) - (pal_vs >>> 1) - (pal_vs >>> 2);
    wire signed [12:0] pal_b_rec = pal_ys + pal_us + (pal_us >>> 1) + (pal_us >>> 2);
    wire [23:0] pal_rgb_s4 = {clamp8_s(pal_r_rec), clamp8_s(pal_g_rec), clamp8_s(pal_b_rec)};

    // GigaScreen & Handheld LCD RGB343 expansion from tfb_prev_s4
    wire [23:0] tfb_prev_rgb_s4 = {
        tfb_prev_s4[9:7], tfb_prev_s4[9:7], tfb_prev_s4[9:8],
        tfb_prev_s4[6:3], tfb_prev_s4[6:3],
        tfb_prev_s4[2:0], tfb_prev_s4[2:0], tfb_prev_s4[2:1]
    };

    // Handheld LCD (5*cur + 3*prev) >> 3
    /* verilator lint_off UNUSEDSIGNAL */
    wire [10:0] lcd_r = ({3'b0, mat_s4[23:16]} << 2) + {3'b0, mat_s4[23:16]} + ({3'b0, tfb_prev_rgb_s4[23:16]} << 1) + {3'b0, tfb_prev_rgb_s4[23:16]};
    wire [10:0] lcd_g = ({3'b0, mat_s4[15:8]}  << 2) + {3'b0, mat_s4[15:8]}  + ({3'b0, tfb_prev_rgb_s4[15:8]}  << 1) + {3'b0, tfb_prev_rgb_s4[15:8]};
    wire [10:0] lcd_b = ({3'b0, mat_s4[7:0]}   << 2) + {3'b0, mat_s4[7:0]}   + ({3'b0, tfb_prev_rgb_s4[7:0]}   << 1) + {3'b0, tfb_prev_rgb_s4[7:0]};
    /* verilator lint_on UNUSEDSIGNAL */
    wire [23:0] lcd_blend_s4 = {lcd_r[10:3], lcd_g[10:3], lcd_b[10:3]};

    // Color Bloom halation: E + scaled_bloom
    wire [23:0] bloom_hal_s4 = {
        sat8_u({2'b0, e_s4[23:16]} + {2'b0, d2_s4[23:16]}),
        sat8_u({2'b0, e_s4[15:8]}  + {2'b0, d2_s4[15:8]}),
        sat8_u({2'b0, e_s4[7:0]}   + {2'b0, d2_s4[7:0]})
    };

    // PVM gentle S-curve
    wire [23:0] pvm_rgb_s4 = {sc_curve(mat_s4[23:16]), sc_curve(mat_s4[15:8]), sc_curve(mat_s4[7:0])};

    // Mode-selective Bayer 4x4 RGB565 ordered dither:
    // Applied strictly in Handheld mode (dither_en_frame=1) and ONLY on smooth-gradient
    // phosphor/bloom/PAL/CRT modes. Crisp/flat modes stay grain-free on both Handheld and Dock.
    wire mode_needs_dither = (eff_mode == 4'd1)  || (eff_mode == 4'd3)  || (eff_mode == 4'd6)  ||
                             (eff_mode == 4'd7)  || (eff_mode == 4'd8)  || (eff_mode == 4'd9)  ||
                             (eff_mode == 4'd10) || (eff_mode == 4'd12) || (eff_mode == 4'd15);
    wire [7:0]  b_thr      = bayer4x4(p_dy_s5, p_dx_s5);
    wire [23:0] dither_out = (eff_mode == 4'd0) ? e_s5 :
                             (!dither_en_frame || !mode_needs_dither) ? mode_rgb_s5 : {
        sat8_u({2'b0, mode_rgb_s5[23:16]} + {6'b0, b_thr[3:1]}),
        sat8_u({2'b0, mode_rgb_s5[15:8]}  + {7'b0, b_thr[3:2]}),
        sat8_u({2'b0, mode_rgb_s5[7:0]}   + {6'b0, b_thr[3:1]})
    };

    always @(posedge clk_56 or negedge reset_n) begin
        if (!reset_n) begin
            p_de_s0    <= 1'b0; p_de_s1    <= 1'b0; p_de_s2    <= 1'b0; p_de_s3    <= 1'b0; p_de_s4    <= 1'b0; p_de_s5    <= 1'b0;
            p_hs_s0    <= 1'b0; p_hs_s1    <= 1'b0; p_hs_s2    <= 1'b0; p_hs_s3    <= 1'b0; p_hs_s4    <= 1'b0; p_hs_s5    <= 1'b0;
            p_vs_s0    <= 1'b0; p_vs_s1    <= 1'b0; p_vs_s2    <= 1'b0; p_vs_s3    <= 1'b0; p_vs_s4    <= 1'b0; p_vs_s5    <= 1'b0;
            p_frm_s0   <= 1'b0; p_frm_s1   <= 1'b0; p_frm_s2   <= 1'b0; p_frm_s3   <= 1'b0; p_frm_s4   <= 1'b0; p_frm_s5   <= 1'b0;
            p_paper_s1 <= 1'b0; p_paper_s2 <= 1'b0; p_paper_s3 <= 1'b0; p_paper_s4 <= 1'b0;
            p_subx_s0  <= 1'b0; p_subx_s1  <= 1'b0; p_subx_s2  <= 1'b0; p_subx_s3  <= 1'b0; p_subx_s4  <= 1'b0; p_subx_s5  <= 1'b0;
            p_suby_s0  <= 1'b0; p_suby_s1  <= 1'b0; p_suby_s2  <= 1'b0; p_suby_s3  <= 1'b0; p_suby_s4  <= 1'b0; p_suby_s5  <= 1'b0;
            p_dx_s0    <= 2'd0; p_dx_s1    <= 2'd0; p_dx_s2    <= 2'd0; p_dx_s3    <= 2'd0; p_dx_s4    <= 2'd0; p_dx_s5    <= 2'd0;
            p_dy_s0    <= 2'd0; p_dy_s1    <= 2'd0; p_dy_s2    <= 2'd0; p_dy_s3    <= 2'd0; p_dy_s4    <= 2'd0; p_dy_s5    <= 2'd0;
            p_srcx_s0  <= 9'd0; p_srcx_s1  <= 9'd0; p_srcx_s2  <= 9'd0; p_srcx_s3  <= 9'd0;
            paper_addr  <= 16'd0;
            tfb_bank_s1 <= 2'd0;
            tfb_addr_s1 <= 14'd0;
            tfb_hit_s1  <= 1'b0;
            tfb_prev_s2 <= 10'd0; tfb_prev_s3 <= 10'd0; tfb_prev_s4 <= 10'd0;
            tfb_new_s2  <= 10'd0; tfb_new_s3  <= 10'd0; tfb_new_s4  <= 10'd0;
            y10_s1      <= 10'd0;
            y8_bloom_s1 <= 8'd0;
            e_s1        <= 24'd0; e_s2 <= 24'd0; e_s3 <= 24'd0; e_s4 <= 24'd0; e_s5 <= 24'd0;
            blm_s1      <= 24'd0; blm_s2 <= 24'd0; blm_s3 <= 24'd0; blm_s4 <= 24'd0;
            aux_s1      <= 24'd0; aux_s2 <= 24'd0; aux_s3 <= 24'd0; aux_s4 <= 24'd0;
            y8_s2       <= 8'd0;  y8_s3 <= 8'd0;
            yb_s2       <= 8'd0;  yb_s3 <= 8'd0;
            mat_s4      <= 24'd0;
            d2_s4       <= 24'd0;
            pal_y_s4    <= 8'd0;
            pal_u_s4    <= 8'sd0;
            pal_v_s4    <= 8'sd0;
            pal_y_d1    <= 8'd0;
            pal_y_d2    <= 8'd0;
            pal_u_d1    <= 8'sd0;
            pal_v_d1    <= 8'sd0;
            mode_rgb_s5 <= 24'd0;
            out_rgb      <= 24'd0;
            out_de       <= 1'b0;
            out_hs       <= 1'b0;
            out_vs       <= 1'b0;
            out_vbl      <= 1'b1;
            out_ce_pix   <= 1'b0;
            out_scale_2x <= 1'b0;
            out_slot_idx <= 11'd0;
        end else begin
            // S0 -> S1 -> S2 -> S3 -> S4 -> S5 control & coordinate pipeline
            if (ce_28) begin
                p_de_s0    <= p0_de_w;
                p_hs_s0    <= p0_hs_w;
                p_vs_s0    <= p0_vs_w;
                p_frm_s0   <= out_frame_active;
                p_subx_s0  <= p0_sub_x_w;
                p_suby_s0  <= out_sub_row;
                p_dx_s0    <= p0_x_w[1:0];
                p_dy_s0    <= active_2x ? {out_row_idx[0], out_sub_row} : out_row_idx[1:0];
                p_srcx_s0  <= p0_src_x_w;
            end
            p_de_s1 <= p_de_s0; p_de_s2 <= p_de_s1; p_de_s3 <= p_de_s2; p_de_s4 <= p_de_s3; p_de_s5 <= p_de_s4;
            p_hs_s1 <= p_hs_s0; p_hs_s2 <= p_hs_s1; p_hs_s3 <= p_hs_s2; p_hs_s4 <= p_hs_s3; p_hs_s5 <= p_hs_s4;
            p_vs_s1 <= p_vs_s0; p_vs_s2 <= p_vs_s1; p_vs_s3 <= p_vs_s2; p_vs_s4 <= p_vs_s3; p_vs_s5 <= p_vs_s4;
            p_frm_s1 <= p_frm_s0; p_frm_s2 <= p_frm_s1; p_frm_s3 <= p_frm_s2; p_frm_s4 <= p_frm_s3; p_frm_s5 <= p_frm_s4;
            p_paper_s2 <= p_paper_s1; p_paper_s3 <= p_paper_s2; p_paper_s4 <= p_paper_s3;
            p_subx_s1 <= p_subx_s0; p_subx_s2 <= p_subx_s1; p_subx_s3 <= p_subx_s2; p_subx_s4 <= p_subx_s3; p_subx_s5 <= p_subx_s4;
            p_suby_s1 <= p_suby_s0; p_suby_s2 <= p_suby_s1; p_suby_s3 <= p_suby_s2; p_suby_s4 <= p_suby_s3; p_suby_s5 <= p_suby_s4;
            p_dx_s1 <= p_dx_s0; p_dx_s2 <= p_dx_s1; p_dx_s3 <= p_dx_s2; p_dx_s4 <= p_dx_s3; p_dx_s5 <= p_dx_s4;
            p_dy_s1 <= p_dy_s0; p_dy_s2 <= p_dy_s1; p_dy_s3 <= p_dy_s2; p_dy_s4 <= p_dy_s3; p_dy_s5 <= p_dy_s4;
            p_srcx_s1 <= p_srcx_s0; p_srcx_s2 <= p_srcx_s1; p_srcx_s3 <= p_srcx_s2;

            // S1 (ce_28 == 0): capture 3x3 pixel & TFB read metadata
            if (!ce_28) begin
                p_paper_s1  <= pxE_paper;
                e_s1        <= pxE;
                blm_s1      <= bloom2d_rgb_w;
                aux_s1      <= (eff_mode == 4'd4)  ? dedither_rgb_w :
                               (eff_mode == 4'd13) ? mmpx_rgb_w :
                               (eff_mode == 4'd14) ? se_rgb_w : pxE;
                y10_s1      <= y10_sum_s0[10:1];
                y8_bloom_s1 <= y10_blm_s0[10:3];
                tfb_bank_s1 <= paper_addr[15:14];
                tfb_addr_s1 <= paper_addr[13:0];
                tfb_hit_s1  <= p_de_s0 && pxE_paper && !active_2x && !lib_mode_frame;
                if (!p_frm_s0) begin
                    paper_addr <= 16'd0;
                end
            end else begin
                // S2 (ce_28 == 1): TFB write happens concurrently; advance paper_addr
                if (tfb_hit_s1 && (paper_addr < 16'd49151)) begin
                    paper_addr <= paper_addr + 16'd1;
                end
            end

            // S2 -> S3 -> S4 -> S5 payload propagation
            e_s2   <= e_s1;   e_s3   <= e_s2;   e_s4   <= e_s3;   e_s5   <= e_s4;
            blm_s2 <= blm_s1; blm_s3 <= blm_s2; blm_s4 <= blm_s3;
            aux_s2 <= aux_s1; aux_s3 <= aux_s2; aux_s4 <= aux_s3;

            y8_s2  <= y10_s1[9:2]; y8_s3 <= y8_s2;
            yb_s2  <= y8_bloom_s1; yb_s3 <= yb_s2;

            tfb_prev_s2 <= tfb_prev_mux;
            tfb_prev_s3 <= tfb_prev_s2;
            tfb_prev_s4 <= tfb_prev_s3;

            tfb_new_s2  <= p39_next;
            tfb_new_s3  <= tfb_new_s2;
            tfb_new_s4  <= tfb_new_s3;

            // S3 -> S4: capture DSP outputs & PAL delay-line U/V
            mat_s4 <= {mat_r_s4, mat_g_s4, mat_b_s4};
            d2_s4  <= {d2_r_s4, d2_g_s4, d2_b_s4};
            if (ce_28) begin : blk_pal_uv
                reg signed [8:0] u_mix, v_mix;
                u_mix = ($signed({sum_g[14], sum_g[14:7]}) + $signed({pal_uv_q[15], pal_uv_q[15:8]})) >>> 1;
                v_mix = ($signed({sum_b[14], sum_b[14:7]}) + $signed({pal_uv_q[7],  pal_uv_q[7:0]}))  >>> 1;
                pal_y_s4 <= mat_r_s4;
                pal_u_s4 <= u_mix[7:0];
                pal_v_s4 <= v_mix[7:0];
                pal_y_d1 <= pal_y_s4;
                pal_y_d2 <= pal_y_d1;
                pal_u_d1 <= pal_u_s4;
                pal_v_d1 <= pal_v_s4;
            end

            // S4 -> S5: select final mode output before Bayer dither
            case (eff_mode)
                4'd0:    mode_rgb_s5 <= e_s4;
                4'd1:    mode_rgb_s5 <= mat_s4;
                4'd2:    mode_rgb_s5 <= pvm_rgb_s4;
                4'd3:    mode_rgb_s5 <= pal_rgb_s4;
                4'd4:    mode_rgb_s5 <= aux_s4;
                4'd5:    mode_rgb_s5 <= p_paper_s4 ? blend_50_50(e_s4, tfb_prev_rgb_s4) : e_s4;
                4'd6:    mode_rgb_s5 <= bloom_hal_s4;
                4'd7,
                4'd8,
                4'd9,
                4'd10,
                4'd12:   mode_rgb_s5 <= lut_q_s4;
                4'd11:   mode_rgb_s5 <= p_paper_s4 ? lcd_blend_s4 : mat_s4;
                4'd13,
                4'd14:   mode_rgb_s5 <= aux_s4;
                4'd15:   mode_rgb_s5 <= d2_s4;
                default: mode_rgb_s5 <= e_s4;
            endcase

            // Stage Out: aligned to ce_28
            if (ce_28) begin
                out_de       <= p_de_s5;
                out_hs       <= p_hs_s5;
                out_vs       <= p_vs_s5;
                out_vbl      <= !p_frm_s5;
                out_ce_pix   <= p_de_s5;
                out_rgb      <= p_de_s5 ? dither_out : 24'd0;
                out_scale_2x <= active_2x;
                out_slot_idx <= target_slot_idx;
            end else begin
                out_ce_pix   <= 1'b0;
            end
        end
    end

endmodule
