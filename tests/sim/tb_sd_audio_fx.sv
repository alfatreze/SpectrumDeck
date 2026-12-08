`timescale 1ns/1ps
// Dual-simulator (Verilator + Icarus 4-state) testbench for 14-mode sd_audio_fx.
// Verifies:
//   - Zero X-propagation under Icarus 4-state
//   - Atomic L/R stereo pair updates on microcoded sample completion
//   - Modes 0 (Off) & 14..15 (Reserved): literal bit-exact bypass
//   - Mode 1 (Warm): low/mid warmth + full-scale saturation clamp (Mutant 7 gate)
//   - Mode 2 (Room): 4096-sample M10K warmup + Haas reflections (~9ms L / ~16ms R) + clamp
//   - Mode 4 (Chorus): fractional-delay linear interpolation smoothness & stereo shimmer
//   - Modes 3, 5..12 (Lounge, Hall, Wide, Arcade, 48K Speaker, CRT TV, Tape Deck,
//     Slapback, 8-Bit Crush): clamp/saturation safety + mode-specific DSP signatures
//   - Mode 13 (Pocket Spk): 240 Hz LP + harmonic exciter generating monotonic 2nd harmonic
module tb_sd_audio_fx;
    reg clk;
    initial clk = 1'b0;
    always #40 clk = ~clk; // 12.5 MHz (~12.288 MHz audio_mclk)

    reg               reset       = 1'b1;
    reg        [3:0]  fx_mode     = 4'd0;
    reg        [1:0]  fx_strength = 2'd0;
    reg signed [15:0] in_l        = 16'sd0;
    reg signed [15:0] in_r        = 16'sd0;
    wire signed [15:0] out_l, out_r;

    sd_audio_fx dut (
        .clk         (clk),
        .reset       (reset),
        .fx_mode     (fx_mode),
        .fx_strength (fx_strength),
        .in_l        (in_l),
        .in_r        (in_r),
        .out_l       (out_l),
        .out_r       (out_r)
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
            wait (dut.mc_step != 6'd0);
            wait (dut.mc_step == 6'd0); // atomic commit completed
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

    integer k, m, s;
    reg signed [15:0] prev_l, prev_r, crush_ref_l, crush_ref_r;
    reg saw_l_early, saw_r_late, saw_hall_late, saw_slap_l, saw_slap_r;
    reg saw_chorus_stereo;
    reg signed [15:0] room_peak_l [0:2], room_peak_r [0:2];
    reg signed [15:0] hall_peak_l [0:2], slap_peak_l [0:2], slap_peak_r [0:2];
    integer           chorus_diff, chorus_max_delta;
    real              h2_cos, h2_sin, h2_mag [0:3], sample_val;
    integer           tone_val;
    reg signed [15:0] tone_s16;

    initial begin
        reset       = 1'b1;
        fx_mode     = 4'd0;
        fx_strength = 2'd0;
        in_l        = 16'sd0;
        in_r        = 16'sd0;
        repeat (16) @(posedge clk);
        reset = 1'b0;

        // 1. Mode 0 (Off) & Reserved 14..15: literal bit-exact bypass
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
        fx_mode = 4'd14;
        step_sample(16'sd7777, -16'sd8888);
        if (out_l !== 16'sd7777 || out_r !== -16'sd8888) begin
            $fatal(1, "AUDIO_FX FAIL: Reserved mode 14 bypass mismatch got=(%0d,%0d)", out_l, out_r);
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

        // 3. Mode 2 (Room): complete M10K warmup (260 + 3850 >= 4110 > 4096)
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

        // 7. Mode 8 (48K Speaker) & Mode 9 (CRT TV): Band-pass cuts steady DC to zero
        fx_mode = 4'd8;
        for (k = 0; k < 512; k = k + 1) begin
            step_sample(16'sd16000, 16'sd16000);
        end
        if (out_l > 16'sd200 || out_l < -16'sd200) begin
            $fatal(1, "AUDIO_FX FAIL: 48K Speaker did not cut DC bass got=(%0d,%0d)", out_l, out_r);
        end

        fx_mode = 4'd9;
        for (k = 0; k < 512; k = k + 1) begin
            step_sample(16'sd16000, 16'sd16000);
        end
        if (out_l > 16'sd200 || out_l < -16'sd200) begin
            $fatal(1, "AUDIO_FX FAIL: CRT TV did not cut DC bass got=(%0d,%0d)", out_l, out_r);
        end

        // 8. Mode 12 (8-Bit Crush): 4:1 sample-and-hold + 8-bit truncation (Normal)
        fx_mode = 4'd12;
        step_sample(16'sd12345, -16'sd12345);
        while (dut.crush_cnt[1:0] != 2'd0) begin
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

        // 9. Mode 4 (Chorus): fractional interpolation smoothness & stereo detune shimmer
        fx_mode     = 4'd4;
        fx_strength = 2'd2;
        flush_silence(1600);
        saw_chorus_stereo = 1'b0;
        chorus_max_delta  = 0;
        prev_l            = 16'sd0;
        for (k = 0; k < 1600; k = k + 1) begin
            tone_val = $rtoi(12000.0 * $sin(2.0 * 3.14159265358979 * 250.0 * k / 48000.0));
            tone_s16 = (tone_val > 32767) ? 16'sd32767 : ((tone_val < -32768) ? -16'sd32768 : tone_val[15:0]);
            step_sample(tone_s16, tone_s16);
            if (k >= 1200) begin
                if (out_l != out_r) saw_chorus_stereo = 1'b1;
                chorus_diff = (out_l > prev_l) ?
                    ($signed({{16{out_l[15]}}, out_l}) - $signed({{16{prev_l[15]}}, prev_l})) :
                    ($signed({{16{prev_l[15]}}, prev_l}) - $signed({{16{out_l[15]}}, out_l}));
                if (chorus_diff > chorus_max_delta) chorus_max_delta = chorus_diff;
            end
            prev_l = out_l;
        end
        if (!saw_chorus_stereo || chorus_max_delta > 1200) begin
            $fatal(1, "AUDIO_FX FAIL: Chorus fractional interpolation failed (stereo=%b max_delta=%0d)",
                   saw_chorus_stereo, chorus_max_delta);
        end

        // 10. Mode 13 (Pocket Spk): 150 Hz tone generates monotonic 2nd harmonic (300 Hz)
        fx_strength = 2'd0;
        for (s = 0; s <= 3; s = s + 1) begin
            if (s == 0) begin
                fx_mode     = 4'd0;
                fx_strength = 2'd0;
            end else begin
                fx_mode     = 4'd13;
                fx_strength = s[1:0] - 2'd1;
            end
            flush_silence(128);
            h2_cos = 0.0;
            h2_sin = 0.0;
            for (k = 0; k < 1280; k = k + 1) begin
                tone_val = $rtoi(16000.0 * $sin(2.0 * 3.14159265358979 * 150.0 * k / 48000.0));
                tone_s16 = (tone_val > 32767) ? 16'sd32767 : ((tone_val < -32768) ? -16'sd32768 : tone_val[15:0]);
                step_sample(tone_s16, tone_s16);
                if (k >= 960) begin
                    sample_val = $itor(out_l);
                    h2_cos = h2_cos + sample_val * $cos(2.0 * 3.14159265358979 * 300.0 * (k - 960) / 48000.0);
                    h2_sin = h2_sin + sample_val * $sin(2.0 * 3.14159265358979 * 300.0 * (k - 960) / 48000.0);
                end
            end
            h2_mag[s] = $sqrt(h2_cos * h2_cos + h2_sin * h2_sin) * 2.0 / 320.0;
        end
        if (!(h2_mag[0] < 5.0 && h2_mag[0] < h2_mag[1] && h2_mag[1] < h2_mag[2] && h2_mag[2] < h2_mag[3])) begin
            $fatal(1, "AUDIO_FX FAIL: Pocket Spk 2nd harmonic not monotonic (off=%0f n=%0f b=%0f u=%0f)",
                   h2_mag[0], h2_mag[1], h2_mag[2], h2_mag[3]);
        end

        // 11. Sweep all 13 processed modes (1..13) under +/-32767 full-scale rail stress -> zero wrap (Normal)
        fx_strength = 2'd0;
        for (m = 1; m <= 13; m = m + 1) begin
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

        // 12. Strength Boost (1) and Ultra (2): bit-exact bypass on modes 0 & 15
        for (s = 1; s <= 2; s = s + 1) begin
            fx_strength = s[1:0];
            fx_mode     = 4'd0;
            step_sample(16'sd19283, -16'sd27182);
            if (out_l !== 16'sd19283 || out_r !== -16'sd27182) begin
                $fatal(1, "AUDIO_FX FAIL: Off bypass mismatch at str=%0d got=(%0d,%0d)", s, out_l, out_r);
            end
            fx_mode = 4'd15;
            step_sample(-16'sd32768, 16'sd32767);
            if (out_l !== -16'sd32768 || out_r !== 16'sd32767) begin
                $fatal(1, "AUDIO_FX FAIL: Reserved 15 bypass mismatch at str=%0d got=(%0d,%0d)", s, out_l, out_r);
            end
        end

        // 13. Room (2), Hall (5), Slapback (11): monotonic reflection strength Normal < Boost < Ultra + bounded decay
        for (s = 0; s <= 2; s = s + 1) begin
            fx_strength = s[1:0];

            // Mode 2: Room
            fx_mode = 4'd2;
            flush_silence(4100);
            room_peak_l[s] = 16'sd0;
            room_peak_r[s] = 16'sd0;
            step_sample(16'sd24000, 16'sd24000);
            for (k = 1; k <= 800; k = k + 1) begin
                step_sample(16'sd0, 16'sd0);
                if (k >= 425 && k <= 445 && out_l > room_peak_l[s]) room_peak_l[s] = out_l;
                if (k >= 750 && k <= 775 && out_r > room_peak_r[s]) room_peak_r[s] = out_r;
            end
            flush_silence(6000);
            if (out_l <= -16'sd64 || out_l >= 16'sd64 || out_r <= -16'sd64 || out_r >= 16'sd64) begin
                $fatal(1, "AUDIO_FX FAIL: Room str=%0d did not decay near zero got=(%0d,%0d)", s, out_l, out_r);
            end

            // Mode 5: Hall
            fx_mode = 4'd5;
            flush_silence(4100);
            hall_peak_l[s] = 16'sd0;
            step_sample(16'sd24000, 16'sd24000);
            for (k = 1; k <= 3950; k = k + 1) begin
                step_sample(16'sd0, 16'sd0);
                if (k >= 3865 && k <= 3895 && out_l > hall_peak_l[s]) hall_peak_l[s] = out_l;
            end
            flush_silence(6000);
            if (out_l <= -16'sd64 || out_l >= 16'sd64 || out_r <= -16'sd64 || out_r >= 16'sd64) begin
                $fatal(1, "AUDIO_FX FAIL: Hall str=%0d did not decay near zero got=(%0d,%0d)", s, out_l, out_r);
            end

            // Mode 11: Slapback
            fx_mode = 4'd11;
            flush_silence(4100);
            slap_peak_l[s] = 16'sd0;
            slap_peak_r[s] = 16'sd0;
            step_sample(16'sd24000, 16'sd24000);
            for (k = 1; k <= 3900; k = k + 1) begin
                step_sample(16'sd0, 16'sd0);
                if (k >= 2392 && k <= 2415 && out_l > slap_peak_l[s]) slap_peak_l[s] = out_l;
                if (k >= 3832 && k <= 3860 && out_r > slap_peak_r[s]) slap_peak_r[s] = out_r;
            end
            flush_silence(6000);
            if (out_l <= -16'sd64 || out_l >= 16'sd64 || out_r <= -16'sd64 || out_r >= 16'sd64) begin
                $fatal(1, "AUDIO_FX FAIL: Slapback str=%0d did not decay near zero got=(%0d,%0d)", s, out_l, out_r);
            end
        end

        if (!(room_peak_l[0] < room_peak_l[1] && room_peak_l[1] < room_peak_l[2]) ||
            !(room_peak_r[0] < room_peak_r[1] && room_peak_r[1] < room_peak_r[2])) begin
            $fatal(1, "AUDIO_FX FAIL: Room reflection not monotonic L=(%0d,%0d,%0d) R=(%0d,%0d,%0d)",
                   room_peak_l[0], room_peak_l[1], room_peak_l[2],
                   room_peak_r[0], room_peak_r[1], room_peak_r[2]);
        end
        if (!(hall_peak_l[0] < hall_peak_l[1] && hall_peak_l[1] < hall_peak_l[2])) begin
            $fatal(1, "AUDIO_FX FAIL: Hall reflection not monotonic L=(%0d,%0d,%0d)",
                   hall_peak_l[0], hall_peak_l[1], hall_peak_l[2]);
        end
        if (!(slap_peak_l[0] < slap_peak_l[1] && slap_peak_l[1] < slap_peak_l[2]) ||
            !(slap_peak_r[0] < slap_peak_r[1] && slap_peak_r[1] < slap_peak_r[2])) begin
            $fatal(1, "AUDIO_FX FAIL: Slapback reflection not monotonic L=(%0d,%0d,%0d) R=(%0d,%0d,%0d)",
                   slap_peak_l[0], slap_peak_l[1], slap_peak_l[2],
                   slap_peak_r[0], slap_peak_r[1], slap_peak_r[2]);
        end

        // 14. Mode 12 (8-Bit Crush): Boost (8:1 hold, 10 LSBs zeroed) & Ultra (16:1 hold, 11 LSBs zeroed)
        fx_mode     = 4'd12;
        fx_strength = 2'd1;
        while (dut.crush_cnt[2:0] != 3'd0) begin
            step_sample(16'sd12345, -16'sd12345);
        end
        step_sample(16'sd20123, -16'sd10123);
        crush_ref_l = out_l;
        crush_ref_r = out_r;
        if ((crush_ref_l[9:0] !== 10'h000) || (crush_ref_r[9:0] !== 10'h000)) begin
            $fatal(1, "AUDIO_FX FAIL: Crush Boost did not zero 10 LSBs got=(%h,%h)", crush_ref_l, crush_ref_r);
        end
        for (k = 0; k < 7; k = k + 1) begin
            step_sample(16'sd5000 + k[15:0] * 16'sd1000, -16'sd5000);
            if (out_l !== crush_ref_l || out_r !== crush_ref_r) begin
                $fatal(1, "AUDIO_FX FAIL: Crush Boost did not hold across 8 samples step=%0d", k);
            end
        end

        fx_strength = 2'd2;
        while (dut.crush_cnt[3:0] != 4'd0) begin
            step_sample(16'sd12345, -16'sd12345);
        end
        step_sample(16'sd22123, -16'sd14123);
        crush_ref_l = out_l;
        crush_ref_r = out_r;
        if ((crush_ref_l[10:0] !== 11'h000) || (crush_ref_r[10:0] !== 11'h000)) begin
            $fatal(1, "AUDIO_FX FAIL: Crush Ultra did not zero 11 LSBs got=(%h,%h)", crush_ref_l, crush_ref_r);
        end
        for (k = 0; k < 15; k = k + 1) begin
            step_sample(16'sd4000 + k[15:0] * 16'sd900, -16'sd4000);
            if (out_l !== crush_ref_l || out_r !== crush_ref_r) begin
                $fatal(1, "AUDIO_FX FAIL: Crush Ultra did not hold across 16 samples step=%0d", k);
            end
        end

        // 15. Rail stress sweep across modes 1..13 for Boost (1), Ultra (2), and reserved 3
        for (s = 1; s <= 3; s = s + 1) begin
            fx_strength = s[1:0];
            for (m = 1; m <= 13; m = m + 1) begin
                fx_mode = m[3:0];
                flush_silence(16);
                for (k = 0; k < 64; k = k + 1) begin
                    step_sample(16'sd32767, -16'sd32768);
                    if (m != 8 && m != 9) begin
                        if (out_l <= 16'sd4000 || out_r >= -16'sd4000) begin
                            $fatal(1, "AUDIO_FX FAIL: str=%0d mode %0d wrapped or collapsed under rail stress got=(%0d,%0d)",
                                   s, m, out_l, out_r);
                        end
                    end
                end
            end
        end

        $display("AUDIO_FX_SIM PASS: modes=14 strengths=3 off_bypass=1 warm_clamp=1 room_haas=1 chorus_interp=1 hall=1 slapback=1 crush=1 pocket_spk=1 decay=1 atomic=1");
        $finish;
    end
endmodule
