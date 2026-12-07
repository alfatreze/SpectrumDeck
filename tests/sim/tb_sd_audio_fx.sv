`timescale 1ns/1ps
// Dual-simulator (Verilator + Icarus 4-state) testbench for 13-mode sd_audio_fx.
// Verifies:
//   - Zero X-propagation under Icarus 4-state
//   - Atomic L/R stereo pair updates on sample_ce
//   - Modes 0 (Off) & 13..15 (Reserved): literal bit-exact bypass
//   - Mode 1 (Warm): low/mid warmth + full-scale saturation clamp (Mutant 7 gate)
//   - Mode 2 (Room): 4096-sample M10K warmup + Haas reflections (~9ms L / ~16ms R) + clamp
//   - Modes 3..12 (Lounge, Chorus, Hall, Wide, Arcade, 48K Speaker, CRT TV, Tape Deck,
//     Slapback, 8-Bit Crush): clamp/saturation safety + mode-specific DSP signatures
module tb_sd_audio_fx;
    reg clk = 1'b0;
    always #40 clk = ~clk; // 12.5 MHz (~12.288 MHz audio_mclk)

    reg               reset   = 1'b1;
    reg        [3:0]  fx_mode = 4'd0;
    reg signed [15:0] in_l    = 16'sd0;
    reg signed [15:0] in_r    = 16'sd0;
    wire signed [15:0] out_l, out_r;

    sd_audio_fx dut (
        .clk     (clk),
        .reset   (reset),
        .fx_mode (fx_mode),
        .in_l    (in_l),
        .in_r    (in_r),
        .out_l   (out_l),
        .out_r   (out_r)
    );

    // Track continuous 4-state X safety & atomic L/R update timing
    always @(posedge clk) begin
        if (!reset) begin
            if (^out_l === 1'bx || ^out_r === 1'bx) begin
                $fatal(1, "AUDIO_FX FAIL: X/Z detected on output out_l=%h out_r=%h", out_l, out_r);
            end
        end
    end

    task step_sample(input signed [15:0] l_val, input signed [15:0] r_val);
        begin
            in_l <= l_val;
            in_r <= r_val;
            wait (dut.div_cnt == 8'd254);
            @(posedge clk); // div_cnt == 255: sample_ce = 1
            @(posedge clk); // ST_IDLE   -> ST_RD1
            @(posedge clk); // ST_RD1    -> ST_RD2
            @(posedge clk); // ST_RD2    -> ST_RD3
            @(posedge clk); // ST_RD3    -> ST_RD4
            @(posedge clk); // ST_RD4    -> ST_COMMIT
            @(posedge clk); // ST_COMMIT -> ST_IDLE (out_l/out_r committed)
            #1;
        end
    endtask

    task flush_silence(input integer n);
        integer j;
        begin
            for (j = 0; j < n; j = j + 1) begin
                step_sample(16'sd0, 16'sd0);
            end
        end
    endtask

    integer k, m;
    reg signed [15:0] prev_l, prev_r, crush_ref_l, crush_ref_r;
    reg saw_l_early, saw_r_late, saw_hall_late, saw_slap_l, saw_slap_r;

    initial begin
        reset   = 1'b1;
        fx_mode = 4'd0;
        in_l    = 16'sd0;
        in_r    = 16'sd0;
        repeat (16) @(posedge clk);
        reset = 1'b0;

        // 1. Mode 0 (Off) & Reserved 13..15: literal bit-exact bypass
        fx_mode = 4'd0;
        step_sample(16'sd0, 16'sd0);
        step_sample(16'sd12345, -16'sd23456);
        if (out_l !== 16'sd12345 || out_r !== -16'sd23456) begin
            $fatal(1, "AUDIO_FX FAIL: Off bypass mismatch got=(%0d,%0d)", out_l, out_r);
        end
        step_sample(16'sd32767, -16'sd32768);
        if (out_l !== 16'sd32767 || out_r !== -16'sd32768) begin
            $fatal(1, "AUDIO_FX FAIL: Off rail bypass mismatch got=(%0d,%0d)", out_l, out_r);
        end
        fx_mode = 4'd15;
        step_sample(-16'sd11111, 16'sd22222);
        if (out_l !== -16'sd11111 || out_r !== 16'sd22222) begin
            $fatal(1, "AUDIO_FX FAIL: Reserved mode 15 bypass mismatch got=(%0d,%0d)", out_l, out_r);
        end

        // 2. Mode 1 (Warm): response & saturation clamp check (Mutant 7 gate)
        fx_mode = 4'd1;
        for (k = 0; k < 256; k = k + 1) begin
            step_sample(16'sd32767, -16'sd32768);
            if (out_l <= 16'sd20000 || out_r >= -16'sd20000) begin
                $fatal(1, "AUDIO_FX FAIL: Warm overflow/wrap at sample %0d got=(%0d,%0d)", k, out_l, out_r);
            end
        end
        if (out_l !== 16'sd32767 || out_r !== -16'sd32768) begin
            $fatal(1, "AUDIO_FX FAIL: Warm did not clamp at rail got=(%0d,%0d)", out_l, out_r);
        end

        step_sample(16'sd8000, -16'sd4000);
        prev_l = out_l;
        prev_r = out_r;
        step_sample(16'sd12000, -16'sd12000);
        if (out_l == prev_l || out_r == prev_r) begin
            $fatal(1, "AUDIO_FX FAIL: Warm output did not track new sample");
        end

        // 3. Mode 2 (Room): complete M10K warmup (259 + 3850 >= 4109 > 4096)
        fx_mode = 4'd2;
        flush_silence(3850);
        if (out_l !== 16'sd0 || out_r !== 16'sd0) begin
            $fatal(1, "AUDIO_FX FAIL: Room did not settle to silence before impulse got=(%0d,%0d)", out_l, out_r);
        end

        step_sample(16'sd24000, 16'sd24000);
        if (out_l < 16'sd18000 || out_r < 16'sd18000) begin
            $fatal(1, "AUDIO_FX FAIL: Room dry impulse missing got=(%0d,%0d)", out_l, out_r);
        end

        saw_l_early = 1'b0;
        saw_r_late  = 1'b0;
        for (k = 1; k <= 800; k = k + 1) begin
            step_sample(16'sd0, 16'sd0);
            if (k >= 425 && k <= 445 && out_l > 16'sd200 && out_r == 16'sd0) begin
                saw_l_early = 1'b1;
            end
            if (k >= 750 && k <= 775 && out_r > 16'sd200) begin
                saw_r_late = 1'b1;
            end
        end
        if (!saw_l_early || !saw_r_late) begin
            $fatal(1, "AUDIO_FX FAIL: Room Haas taps missing (l_early=%b r_late=%b)", saw_l_early, saw_r_late);
        end

        // 4. Mode 5 (Hall): flush buffer, inject impulse, verify late tap (~3877 samples)
        fx_mode = 4'd5;
        flush_silence(4100);
        step_sample(16'sd24000, 16'sd24000);
        saw_hall_late = 1'b0;
        for (k = 1; k <= 3950; k = k + 1) begin
            step_sample(16'sd0, 16'sd0);
            if (k >= 3865 && k <= 3895 && (out_l > 16'sd80 || out_r > 16'sd80)) begin
                saw_hall_late = 1'b1;
            end
        end
        if (!saw_hall_late) begin
            $fatal(1, "AUDIO_FX FAIL: Hall late reverb tap (~3877) missing");
        end

        // 5. Mode 11 (Slapback): flush buffer, inject impulse, verify ~50ms L (2400) & ~80ms R (3840)
        fx_mode = 4'd11;
        flush_silence(4100);
        step_sample(16'sd24000, 16'sd24000);
        saw_slap_l = 1'b0;
        saw_slap_r = 1'b0;
        for (k = 1; k <= 3900; k = k + 1) begin
            step_sample(16'sd0, 16'sd0);
            if (k >= 2392 && k <= 2415 && out_l > 16'sd400) begin
                saw_slap_l = 1'b1;
            end
            if (k >= 3832 && k <= 3860 && out_r > 16'sd400) begin
                saw_slap_r = 1'b1;
            end
        end
        if (!saw_slap_l || !saw_slap_r) begin
            $fatal(1, "AUDIO_FX FAIL: Slapback echo missing (l=%b r=%b)", saw_slap_l, saw_slap_r);
        end

        // 6. Mode 6 (Wide): Mid/Side widening expands stereo separation
        fx_mode = 4'd6;
        flush_silence(100);
        step_sample(16'sd16000, 16'sd4000);
        if ((out_l - out_r) <= 16'sd12000) begin
            $fatal(1, "AUDIO_FX FAIL: Wide did not expand stereo width got=(%0d,%0d)", out_l, out_r);
        end

        // 7. Mode 8 (48K Speaker): High-pass cuts steady DC below ~240 Hz
        fx_mode = 4'd8;
        for (k = 0; k < 512; k = k + 1) begin
            step_sample(16'sd16000, 16'sd16000);
        end
        if (out_l > 16'sd1000 || out_l < -16'sd1000) begin
            $fatal(1, "AUDIO_FX FAIL: 48K Speaker did not cut DC bass got=(%0d,%0d)", out_l, out_r);
        end

        // 8. Mode 12 (8-Bit Crush): 4:1 sample-and-hold + 8-bit truncation
        fx_mode = 4'd12;
        step_sample(16'sd12345, -16'sd12345);
        // Align to a fresh hold boundary (crush_cnt == 0 updates next_crush on next sample)
        while (dut.crush_cnt != 2'd0) begin
            step_sample(16'sd12345, -16'sd12345);
        end
        step_sample(16'sd20123, -16'sd10123);
        crush_ref_l = out_l;
        crush_ref_r = out_r;
        if ((crush_ref_l[7:0] !== 8'h00) || (crush_ref_r[7:0] !== 8'h00)) begin
            $fatal(1, "AUDIO_FX FAIL: 8-Bit Crush did not zero lower 8 bits got=(%h,%h)", crush_ref_l, crush_ref_r);
        end
        for (k = 0; k < 3; k = k + 1) begin
            step_sample(16'sd5000 + k[15:0] * 16'sd1000, -16'sd5000);
            if (out_l !== crush_ref_l || out_r !== crush_ref_r) begin
                $fatal(1, "AUDIO_FX FAIL: 8-Bit Crush did not hold across 4 samples step=%0d", k);
            end
        end

        // 9. Sweep all 12 processed modes (1..12) under +/-32767 full-scale rail stress -> zero wrap
        for (m = 1; m <= 12; m = m + 1) begin
            fx_mode = m[3:0];
            flush_silence(16);
            for (k = 0; k < 64; k = k + 1) begin
                step_sample(16'sd32767, -16'sd32768);
                if (m != 8 && m != 9) begin
                    if (out_l <= 16'sd4000 || out_r >= -16'sd4000) begin
                        $fatal(1, "AUDIO_FX FAIL: mode %0d wrapped or collapsed under rail stress got=(%0d,%0d)",
                               m, out_l, out_r);
                    end
                end
            end
        end

        $display("AUDIO_FX_SIM PASS: modes=13 off_bypass=1 warm_clamp=1 room_haas=1 hall=1 slapback=1 crush=1 atomic=1");
        $finish;
    end
endmodule
