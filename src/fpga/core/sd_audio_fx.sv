// SPDX-License-Identifier: MIT
// Post-mix stereo Audio FX processor running on audio_mclk (12.288 MHz) at 48.000 kHz.
//
// Design lessons applied from Tau Alpha Halcyon audio pipeline:
//   - B-649: Clocked strictly from exact sample_ce (48.000 kHz) and commits (out_l, out_r)
//            atomically on the same clock edge so I2S never sees a split stereo pair.
//   - B-627: Delay line uses pure simple-dual-port M10K RAM with no reset clearing loop
//            (0 MLABs, 0 DSPs) plus warmup muting until the delay buffer is populated.
//   - Saturation clamp on every processed stage (never wraps) and true bit-exact Off bypass.
//
// Modes (fx_mode):
//   2'd0: Off  - Bit-exact bypass
//   2'd1: Warm - Gentle low-end body warmth + soft treble roll-off with dry headroom
//   2'd2: Room - Subtle damped early-reflection Haas stereo acoustic space (~9 ms L / ~16 ms R)
//   2'd3: Reserved (treated as Off)
`default_nettype none

module sd_audio_fx (
    input  wire               clk,      // audio_mclk (12.288 MHz)
    input  wire               reset,    // active-high synchronous/async reset
    input  wire        [1:0]  fx_mode,
    input  wire signed [15:0] in_l,
    input  wire signed [15:0] in_r,
    output reg  signed [15:0] out_l,
    output reg  signed [15:0] out_r
);
    // Exact 12.288 MHz / 256 = 48.000 kHz sample tick
    reg [7:0] div_cnt;
    wire sample_ce = (div_cnt == 8'd255);

    // Pure simple dual-port M10K circular delay buffer (1024 x 16b, no reset loop -> 0 MLABs)
    (* ramstyle = "M10K, no_rw_check" *) reg signed [15:0] delay_ram [0:1023];
    reg               ram_we;
    reg        [9:0]  ram_waddr;
    reg        [9:0]  ram_raddr;
    reg signed [15:0] ram_wdata;
    reg signed [15:0] ram_rdata;

`ifndef SYNTHESIS
    integer init_i;
    initial begin
        for (init_i = 0; init_i < 1024; init_i = init_i + 1) begin
            delay_ram[init_i] = 16'sd0;
        end
    end
`endif

    always @(posedge clk) begin
        if (ram_we) begin
            delay_ram[ram_waddr] <= ram_wdata;
        end
        ram_rdata <= delay_ram[ram_raddr];
    end

    localparam [1:0] ST_IDLE   = 2'd0;
    localparam [1:0] ST_RD_L1  = 2'd1;
    localparam [1:0] ST_RD_R1  = 2'd2;
    localparam [1:0] ST_COMMIT = 2'd3;

    reg [1:0]  state;
    reg [9:0]  wr_ptr;
    reg [10:0] warmup_cnt;

    reg signed [15:0] cur_l, cur_r;
    reg signed [15:0] tap_l;

    // Filter state (Q16.5 for Warm 1-pole low-end body & treble roll-off; Q16.2 for Room damping)
    reg signed [22:0] lp_low_l, lp_low_r;
    reg signed [19:0] lp_hi_l,  lp_hi_r;
    reg signed [19:0] damp_l,   damp_r;

    function automatic signed [15:0] clamp16(input signed [18:0] val);
        begin
            if (val > 19'sd32767)
                clamp16 = 16'sd32767;
            else if (val < -19'sd32768)
                clamp16 = -16'sd32768;
            else
                clamp16 = val[15:0];
        end
    endfunction

    always @(posedge clk or posedge reset) begin
        if (reset) begin
            div_cnt    <= 8'd0;
            state      <= ST_IDLE;
            wr_ptr     <= 10'd0;
            warmup_cnt <= 11'd0;
            ram_we     <= 1'b0;
            ram_waddr  <= 10'd0;
            ram_raddr  <= 10'd0;
            ram_wdata  <= 16'sd0;
            cur_l      <= 16'sd0;
            cur_r      <= 16'sd0;
            tap_l      <= 16'sd0;
            lp_low_l   <= 23'sd0;
            lp_low_r   <= 23'sd0;
            lp_hi_l    <= 20'sd0;
            lp_hi_r    <= 20'sd0;
            damp_l     <= 20'sd0;
            damp_r     <= 20'sd0;
            out_l      <= 16'sd0;
            out_r      <= 16'sd0;
        end else begin
            div_cnt <= div_cnt + 8'd1;
            ram_we  <= 1'b0;

            case (state)
                ST_IDLE: begin
                    if (sample_ce) begin
                        cur_l     <= in_l;
                        cur_r     <= in_r;
                        ram_raddr <= wr_ptr - 10'd431; // ~9.0 ms left Haas tap
                        state     <= ST_RD_L1;
                    end
                end

                ST_RD_L1: begin
                    ram_raddr <= wr_ptr - 10'd755; // ~15.7 ms right Haas tap
                    state     <= ST_RD_R1;
                end

                ST_RD_R1: begin
                    tap_l <= ram_rdata;
                    state <= ST_COMMIT;
                end

                ST_COMMIT: begin : blk_commit
                    reg signed [18:0] cur_l_ext, cur_r_ext, mid_ext;
                    reg signed [22:0] l_q5, r_q5, next_low_l, next_low_r;
                    reg signed [19:0] l_q2, r_q2, next_hi_l, next_hi_r;
                    reg signed [19:0] tap_l_q2, tap_r_q2, next_damp_l, next_damp_r;
                    reg signed [18:0] low_l_i, low_r_i, hi_l_i, hi_r_i;
                    reg signed [18:0] damp_l_i, damp_r_i, fb_val;
                    reg signed [18:0] warm_l_sum, warm_r_sum, room_l_sum, room_r_sum;
                    reg signed [15:0] next_out_l, next_out_r;
                    reg               warm_ready;

                    warm_ready = (warmup_cnt == 11'd1024);

                    cur_l_ext = $signed({{3{cur_l[15]}}, cur_l});
                    cur_r_ext = $signed({{3{cur_r[15]}}, cur_r});
                    mid_ext   = (cur_l_ext + cur_r_ext) >>> 1;

                    l_q5 = $signed({{2{cur_l[15]}}, cur_l, 5'd0});
                    r_q5 = $signed({{2{cur_r[15]}}, cur_r, 5'd0});
                    l_q2 = $signed({{2{cur_l[15]}}, cur_l, 2'd0});
                    r_q2 = $signed({{2{cur_r[15]}}, cur_r, 2'd0});

                    // Warm filter updates (~240 Hz low-end body + ~5.5 kHz soft treble roll-off)
                    next_low_l = lp_low_l + ((l_q5 - lp_low_l) >>> 5);
                    next_low_r = lp_low_r + ((r_q5 - lp_low_r) >>> 5);
                    next_hi_l  = (lp_hi_l + l_q2) >>> 1;
                    next_hi_r  = (lp_hi_r + r_q2) >>> 1;
                    lp_low_l  <= next_low_l;
                    lp_low_r  <= next_low_r;
                    lp_hi_l   <= next_hi_l;
                    lp_hi_r   <= next_hi_r;

                    // Room damped reflections (~2.4 kHz air absorption; muted while buffer fills)
                    tap_l_q2    = warm_ready ? $signed({{2{tap_l[15]}}, tap_l, 2'd0}) : 20'sd0;
                    tap_r_q2    = warm_ready ? $signed({{2{ram_rdata[15]}}, ram_rdata, 2'd0}) : 20'sd0;
                    next_damp_l = damp_l + ((tap_l_q2 - damp_l) >>> 2);
                    next_damp_r = damp_r + ((tap_r_q2 - damp_r) >>> 2);
                    damp_l     <= next_damp_l;
                    damp_r     <= next_damp_r;

                    low_l_i  = $signed({{3{next_low_l[22]}}, next_low_l[22:7]});
                    low_r_i  = $signed({{3{next_low_r[22]}}, next_low_r[22:7]});
                    hi_l_i   = $signed({{1{next_hi_l[19]}}, next_hi_l[19:2]});
                    hi_r_i   = $signed({{1{next_hi_r[19]}}, next_hi_r[19:2]});
                    damp_l_i = $signed({{1{next_damp_l[19]}}, next_damp_l[19:2]});
                    damp_r_i = $signed({{1{next_damp_r[19]}}, next_damp_r[19:2]});

                    // Keep delay buffer warm in all modes to prevent clicks when toggling Room
                    fb_val    = mid_ext + ((damp_l_i + damp_r_i) >>> 3); // ~25% passive loop gain
                    ram_we    <= 1'b1;
                    ram_waddr <= wr_ptr;
                    ram_wdata <= clamp16(fb_val);
                    wr_ptr    <= wr_ptr + 10'd1;
                    if (!warm_ready) begin
                        warmup_cnt <= warmup_cnt + 11'd1;
                    end

                    // Compute per-mode outputs with attenuate-only dry headroom + 16-bit clamp
                    warm_l_sum = cur_l_ext - (cur_l_ext >>> 3) + low_l_i - ((cur_l_ext - hi_l_i) >>> 2);
                    warm_r_sum = cur_r_ext - (cur_r_ext >>> 3) + low_r_i - ((cur_r_ext - hi_r_i) >>> 2);

                    room_l_sum = cur_l_ext - (cur_l_ext >>> 3) + (warm_ready ? (damp_l_i >>> 2) : 19'sd0);
                    room_r_sum = cur_r_ext - (cur_r_ext >>> 3) + (warm_ready ? (damp_r_i >>> 2) : 19'sd0);

                    case (fx_mode)
                        2'd1: begin
                            next_out_l = clamp16(warm_l_sum);
                            next_out_r = clamp16(warm_r_sum);
                        end
                        2'd2: begin
                            next_out_l = clamp16(room_l_sum);
                            next_out_r = clamp16(room_r_sum);
                        end
                        default: begin
                            next_out_l = cur_l;
                            next_out_r = cur_r;
                        end
                    endcase

                    // Atomic stereo commit
                    out_l <= next_out_l;
                    out_r <= next_out_r;
                    state <= ST_IDLE;
                end

                default: state <= ST_IDLE;
            endcase
        end
    end
endmodule
