// SPDX-License-Identifier: MIT
// Post-mix stereo Audio FX processor running on audio_mclk (12.288 MHz) at 48.000 kHz.
//
// Design lessons applied from Tau Alpha Halcyon audio pipeline:
//   - B-649: Clocked strictly from exact sample_ce (48.000 kHz) and commits (out_l, out_r)
//            atomically on the same clock edge so I2S never sees a split stereo pair.
//   - B-627: Shared 4096x16 M10K circular delay buffer uses pure simple-dual-port RAM with no
//            reset clearing loop (0 MLABs, 0 DSPs) plus warmup muting until filled.
//   - Saturation clamp / piecewise soft-clip on every processed stage (never wraps) and
//     true bit-exact Off / reserved bypass.
//
// Modes (fx_mode):
//   4'd0:  Off         - Bit-exact bypass
//   4'd1:  Warm        - Low-end body + soft treble roll-off
//   4'd2:  Room        - Damped early-reflection Haas stereo space (~9 ms L / ~16 ms R)
//   4'd3:  Lounge      - Warm + Room combined
//   4'd4:  Chorus      - LFO-modulated stereo detune shimmer
//   4'd5:  Hall        - 4-tap damped concert hall reverb (~85 ms window)
//   4'd6:  Wide        - Mid/Side stereo widener + subtle Haas air
//   4'd7:  Arcade      - Punchy low-shelf boost + piecewise soft-clip saturation
//   4'd8:  48K Speaker - Internal 48K speaker band-pass + mid presence
//   4'd9:  CRT TV      - 1980s RF television speaker curve + stereo narrowing
//   4'd10: Tape Deck   - Wow/flutter LFO modulation + warm treble curve + soft saturation
//   4'd11: Slapback    - Rhythmic stereo ping-pong echo (~50 ms L / ~80 ms R)
//   4'd12: 8-Bit Crush - 12 kHz (4:1) sample-and-hold + 8-bit quantization
//   4'd13..15: Reserved (bit-exact bypass)
`default_nettype none

module sd_audio_fx (
    input  wire               clk,      // audio_mclk (12.288 MHz)
    input  wire               reset,    // active-high synchronous/async reset
    input  wire        [3:0]  fx_mode,
    input  wire signed [15:0] in_l,
    input  wire signed [15:0] in_r,
    output reg  signed [15:0] out_l,
    output reg  signed [15:0] out_r
);
    // Exact 12.288 MHz / 256 = 48.000 kHz sample tick
    reg [7:0] div_cnt;
    wire sample_ce = (div_cnt == 8'd255);

    // Pure simple dual-port M10K circular delay buffer (4096 x 16b, ~8 KiB, no reset loop -> 0 MLABs)
    (* ramstyle = "M10K, no_rw_check" *) reg signed [15:0] delay_ram [0:4095];
    reg               ram_we;
    reg        [11:0] ram_waddr;
    reg        [11:0] ram_raddr;
    reg signed [15:0] ram_wdata;
    reg signed [15:0] ram_rdata;

`ifndef SYNTHESIS
    integer init_i;
    initial begin
        for (init_i = 0; init_i < 4096; init_i = init_i + 1) begin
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

    localparam [2:0] ST_IDLE   = 3'd0;
    localparam [2:0] ST_RD1    = 3'd1;
    localparam [2:0] ST_RD2    = 3'd2;
    localparam [2:0] ST_RD3    = 3'd3;
    localparam [2:0] ST_RD4    = 3'd4;
    localparam [2:0] ST_COMMIT = 3'd5;

    reg [2:0]  state;
    reg [11:0] wr_ptr;
    reg [12:0] warmup_cnt;

    reg signed [15:0] cur_l, cur_r;
    reg signed [15:0] tap1, tap2, tap3;

    // 48 kHz LFO accumulator (0.73..5.9 Hz derived triangle waves for Chorus & Tape Deck)
    reg [15:0] lfo_acc;
    wire [7:0] lfo_tri = lfo_acc[15] ? ~lfo_acc[14:7] : lfo_acc[14:7];
    wire [5:0] lfo_wow = lfo_acc[12] ? ~lfo_acc[11:6] : lfo_acc[11:6];

    // 8-Bit Crush 4:1 sample-and-hold state
    reg [1:0]         crush_cnt;
    reg signed [15:0] crush_l, crush_r;

    // Filter state (Q16.5 for Warm 1-pole low-end body & treble roll-off; Q16.2 for air damping)
    reg signed [22:0] lp_low_l, lp_low_r;
    reg signed [19:0] lp_hi_l,  lp_hi_r;
    reg signed [19:0] damp_l,   damp_r;

    function automatic signed [15:0] clamp16(input signed [19:0] val);
        begin
            if (val > 20'sd32767)
                clamp16 = 16'sd32767;
            else if (val < -20'sd32768)
                clamp16 = -16'sd32768;
            else
                clamp16 = val[15:0];
        end
    endfunction

    function automatic signed [15:0] soft_clip(input signed [19:0] val);
        reg signed [19:0] shaped;
        begin
            if (val > 20'sd24576)
                shaped = 20'sd20480 + ((val - 20'sd24576) >>> 2);
            else if (val > 20'sd16384)
                shaped = 20'sd16384 + ((val - 20'sd16384) >>> 1);
            else if (val < -20'sd24576)
                shaped = -20'sd20480 + ((val + 20'sd24576) >>> 2);
            else if (val < -20'sd16384)
                shaped = -20'sd16384 + ((val + 20'sd16384) >>> 1);
            else
                shaped = val;
            soft_clip = clamp16(shaped);
        end
    endfunction

    always @(posedge clk or posedge reset) begin
        if (reset) begin
            div_cnt    <= 8'd0;
            state      <= ST_IDLE;
            wr_ptr     <= 12'd0;
            warmup_cnt <= 13'd0;
            ram_we     <= 1'b0;
            ram_waddr  <= 12'd0;
            ram_raddr  <= 12'd0;
            ram_wdata  <= 16'sd0;
            cur_l      <= 16'sd0;
            cur_r      <= 16'sd0;
            tap1       <= 16'sd0;
            tap2       <= 16'sd0;
            tap3       <= 16'sd0;
            lfo_acc    <= 16'd0;
            crush_cnt  <= 2'd0;
            crush_l    <= 16'sd0;
            crush_r    <= 16'sd0;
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
                        cur_l   <= in_l;
                        cur_r   <= in_r;
                        lfo_acc <= lfo_acc + 16'd2;
                        case (fx_mode)
                            4'd4:    ram_raddr <= wr_ptr - (12'd700 + {4'd0, lfo_tri});
                            4'd5:    ram_raddr <= wr_ptr - 12'd755;
                            4'd10:   ram_raddr <= wr_ptr - (12'd280 + {6'd0, lfo_wow});
                            4'd11:   ram_raddr <= wr_ptr - 12'd2400;
                            default: ram_raddr <= wr_ptr - 12'd431;
                        endcase
                        state <= ST_RD1;
                    end
                end

                ST_RD1: begin
                    case (fx_mode)
                        4'd4:    ram_raddr <= wr_ptr - (12'd955 - {4'd0, lfo_tri});
                        4'd5:    ram_raddr <= wr_ptr - 12'd1583;
                        4'd10:   ram_raddr <= wr_ptr - (12'd344 - {6'd0, lfo_wow});
                        4'd11:   ram_raddr <= wr_ptr - 12'd3840;
                        default: ram_raddr <= wr_ptr - 12'd755;
                    endcase
                    state <= ST_RD2;
                end

                ST_RD2: begin
                    tap1      <= ram_rdata;
                    ram_raddr <= wr_ptr - 12'd2689; // ~56.0 ms Hall late reflection A
                    state     <= ST_RD3;
                end

                ST_RD3: begin
                    tap2      <= ram_rdata;
                    ram_raddr <= wr_ptr - 12'd3877; // ~80.8 ms Hall late reflection B
                    state     <= ST_RD4;
                end

                ST_RD4: begin
                    tap3  <= ram_rdata;
                    state <= ST_COMMIT;
                end

                ST_COMMIT: begin : blk_commit
                    reg signed [19:0] cur_l_ext, cur_r_ext, mid_ext, side_ext;
                    reg signed [19:0] tap1_ext, tap2_ext, tap3_ext, tap4_ext;
                    reg signed [22:0] l_q5, r_q5, next_low_l, next_low_r;
                    reg signed [19:0] l_q2, r_q2, next_hi_l, next_hi_r;
                    reg signed [19:0] tap1_q2, tap2_q2, next_damp_l, next_damp_r;
                    reg signed [19:0] low_l_i, low_r_i, hi_l_i, hi_r_i;
                    reg signed [19:0] damp_l_i, damp_r_i, fb_val;
                    reg signed [19:0] warm_l_sum, warm_r_sum, room_l_sum, room_r_sum;
                    reg signed [19:0] lounge_l_sum, lounge_r_sum, chorus_l_sum, chorus_r_sum;
                    reg signed [19:0] hall_l_sum, hall_r_sum, wide_l_sum, wide_r_sum;
                    reg signed [19:0] arcade_l_sum, arcade_r_sum, spk_l_base, spk_r_base;
                    reg signed [19:0] crt_l_base, crt_r_base, crt_l_sum, crt_r_sum;
                    reg signed [19:0] tape_l_sum, tape_r_sum, slap_l_sum, slap_r_sum;
                    reg signed [19:0] air_ext;
                    reg signed [15:0] next_crush_l, next_crush_r;
                    reg signed [15:0] next_out_l, next_out_r;
                    reg               warm_ready;

                    warm_ready = (warmup_cnt == 13'd4096);

                    cur_l_ext = $signed({{4{cur_l[15]}}, cur_l});
                    cur_r_ext = $signed({{4{cur_r[15]}}, cur_r});
                    mid_ext   = (cur_l_ext + cur_r_ext) >>> 1;
                    side_ext  = (cur_l_ext - cur_r_ext) >>> 1;

                    tap1_ext  = warm_ready ? $signed({{4{tap1[15]}}, tap1}) : 20'sd0;
                    tap2_ext  = warm_ready ? $signed({{4{tap2[15]}}, tap2}) : 20'sd0;
                    tap3_ext  = warm_ready ? $signed({{4{tap3[15]}}, tap3}) : 20'sd0;
                    tap4_ext  = warm_ready ? $signed({{4{ram_rdata[15]}}, ram_rdata}) : 20'sd0;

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

                    // Air absorption low-pass on primary taps (muted while buffer fills)
                    tap1_q2     = warm_ready ? $signed({{2{tap1[15]}}, tap1, 2'd0}) : 20'sd0;
                    tap2_q2     = warm_ready ? $signed({{2{tap2[15]}}, tap2, 2'd0}) : 20'sd0;
                    next_damp_l = damp_l + ((tap1_q2 - damp_l) >>> 2);
                    next_damp_r = damp_r + ((tap2_q2 - damp_r) >>> 2);
                    damp_l     <= next_damp_l;
                    damp_r     <= next_damp_r;

                    low_l_i  = $signed({{4{next_low_l[22]}}, next_low_l[22:7]});
                    low_r_i  = $signed({{4{next_low_r[22]}}, next_low_r[22:7]});
                    hi_l_i   = $signed({{2{next_hi_l[19]}}, next_hi_l[19:2]});
                    hi_r_i   = $signed({{2{next_hi_r[19]}}, next_hi_r[19:2]});
                    damp_l_i = $signed({{2{next_damp_l[19]}}, next_damp_l[19:2]});
                    damp_r_i = $signed({{2{next_damp_r[19]}}, next_damp_r[19:2]});

                    // 4:1 (12 kHz) 8-bit sample-and-hold updater
                    if (crush_cnt == 2'd0) begin
                        next_crush_l = $signed({cur_l[15:8], 8'h00});
                        next_crush_r = $signed({cur_r[15:8], 8'h00});
                    end else begin
                        next_crush_l = crush_l;
                        next_crush_r = crush_r;
                    end
                    crush_l   <= next_crush_l;
                    crush_r   <= next_crush_r;
                    crush_cnt <= crush_cnt + 2'd1;

                    // Keep shared delay buffer populated cleanly with bounded passive loop gain
                    case (fx_mode)
                        4'd5:    fb_val = mid_ext + ((damp_l_i + damp_r_i + (tap3_ext >>> 1) + (tap4_ext >>> 1)) >>> 3);
                        4'd11:   fb_val = mid_ext + ((damp_l_i + damp_r_i) >>> 3);
                        4'd4,
                        4'd6,
                        4'd10:   fb_val = mid_ext;
                        default: fb_val = mid_ext + ((damp_l_i + damp_r_i) >>> 3);
                    endcase
                    ram_we    <= 1'b1;
                    ram_waddr <= wr_ptr;
                    ram_wdata <= clamp16(fb_val);
                    wr_ptr    <= wr_ptr + 12'd1;
                    if (!warm_ready) begin
                        warmup_cnt <= warmup_cnt + 13'd1;
                    end

                    // Compute per-mode outputs with attenuate-only dry headroom + clamp / soft_clip
                    warm_l_sum   = cur_l_ext - (cur_l_ext >>> 3) + low_l_i - ((cur_l_ext - hi_l_i) >>> 2);
                    warm_r_sum   = cur_r_ext - (cur_r_ext >>> 3) + low_r_i - ((cur_r_ext - hi_r_i) >>> 2);

                    room_l_sum   = cur_l_ext - (cur_l_ext >>> 3) + (warm_ready ? (damp_l_i >>> 2) : 20'sd0);
                    room_r_sum   = cur_r_ext - (cur_r_ext >>> 3) + (warm_ready ? (damp_r_i >>> 2) : 20'sd0);

                    lounge_l_sum = warm_l_sum + (warm_ready ? (damp_l_i >>> 3) : 20'sd0);
                    lounge_r_sum = warm_r_sum + (warm_ready ? (damp_r_i >>> 3) : 20'sd0);

                    chorus_l_sum = cur_l_ext - (cur_l_ext >>> 2) + (tap1_ext >>> 2);
                    chorus_r_sum = cur_r_ext - (cur_r_ext >>> 2) + (tap2_ext >>> 2);

                    hall_l_sum   = cur_l_ext - (cur_l_ext >>> 2) + ((damp_l_i + (tap3_ext >>> 1) + (tap4_ext >>> 2)) >>> 2);
                    hall_r_sum   = cur_r_ext - (cur_r_ext >>> 2) + ((damp_r_i + (tap4_ext >>> 1) + (tap3_ext >>> 2)) >>> 2);

                    air_ext      = (tap1_ext - tap2_ext) >>> 4;
                    wide_l_sum   = mid_ext + side_ext + (side_ext >>> 1) + air_ext;
                    wide_r_sum   = mid_ext - side_ext - (side_ext >>> 1) - air_ext;

                    arcade_l_sum = cur_l_ext - (cur_l_ext >>> 3) + (low_l_i <<< 1);
                    arcade_r_sum = cur_r_ext - (cur_r_ext >>> 3) + (low_r_i <<< 1);

                    spk_l_base   = hi_l_i - (low_l_i <<< 2);
                    spk_r_base   = hi_r_i - (low_r_i <<< 2);

                    crt_l_base   = hi_l_i - (low_l_i <<< 1);
                    crt_r_base   = hi_r_i - (low_r_i <<< 1);
                    crt_l_sum    = crt_l_base - ((crt_l_base - crt_r_base) >>> 2);
                    crt_r_sum    = crt_r_base - ((crt_r_base - crt_l_base) >>> 2);

                    tape_l_sum   = warm_ready ? ((hi_l_i >>> 1) + (tap1_ext >>> 1)) : hi_l_i;
                    tape_r_sum   = warm_ready ? ((hi_r_i >>> 1) + (tap2_ext >>> 1)) : hi_r_i;

                    slap_l_sum   = cur_l_ext - (cur_l_ext >>> 2) + (warm_ready ? (damp_l_i >>> 1) : 20'sd0);
                    slap_r_sum   = cur_r_ext - (cur_r_ext >>> 2) + (warm_ready ? (damp_r_i >>> 1) : 20'sd0);

                    case (fx_mode)
                        4'd1: begin
                            next_out_l = clamp16(warm_l_sum);
                            next_out_r = clamp16(warm_r_sum);
                        end
                        4'd2: begin
                            next_out_l = clamp16(room_l_sum);
                            next_out_r = clamp16(room_r_sum);
                        end
                        4'd3: begin
                            next_out_l = clamp16(lounge_l_sum);
                            next_out_r = clamp16(lounge_r_sum);
                        end
                        4'd4: begin
                            next_out_l = clamp16(chorus_l_sum);
                            next_out_r = clamp16(chorus_r_sum);
                        end
                        4'd5: begin
                            next_out_l = clamp16(hall_l_sum);
                            next_out_r = clamp16(hall_r_sum);
                        end
                        4'd6: begin
                            next_out_l = clamp16(wide_l_sum);
                            next_out_r = clamp16(wide_r_sum);
                        end
                        4'd7: begin
                            next_out_l = soft_clip(arcade_l_sum);
                            next_out_r = soft_clip(arcade_r_sum);
                        end
                        4'd8: begin
                            next_out_l = clamp16(spk_l_base + (spk_l_base >>> 2));
                            next_out_r = clamp16(spk_r_base + (spk_r_base >>> 2));
                        end
                        4'd9: begin
                            next_out_l = clamp16(crt_l_sum);
                            next_out_r = clamp16(crt_r_sum);
                        end
                        4'd10: begin
                            next_out_l = soft_clip(tape_l_sum);
                            next_out_r = soft_clip(tape_r_sum);
                        end
                        4'd11: begin
                            next_out_l = clamp16(slap_l_sum);
                            next_out_r = clamp16(slap_r_sum);
                        end
                        4'd12: begin
                            next_out_l = next_crush_l;
                            next_out_r = next_crush_r;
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
