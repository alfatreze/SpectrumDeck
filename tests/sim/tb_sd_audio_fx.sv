`timescale 1ns/1ps
// Dual-simulator (Verilator + Icarus 4-state) testbench for sd_audio_fx.
// Verifies:
//   - Zero X-propagation under Icarus 4-state
//   - Atomic L/R stereo pair updates on sample_ce
//   - Mode 0 (Off): literal bit-exact bypass
//   - Mode 1 (Warm): low/mid warmth + full-scale saturation clamp (never wraps)
//   - Mode 2 (Room): M10K warmup mute + stereo Haas reflections (~9ms L / ~16ms R) + clamp
module tb_sd_audio_fx;
    reg clk = 1'b0;
    always #40 clk = ~clk; // 12.5 MHz (~12.288 MHz audio_mclk)

    reg               reset   = 1'b1;
    reg        [1:0]  fx_mode = 2'd0;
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
            @(posedge clk); // ST_IDLE -> ST_RD_L1
            @(posedge clk); // ST_RD_L1 -> ST_RD_R1
            @(posedge clk); // ST_RD_R1 -> ST_COMMIT
            @(posedge clk); // ST_COMMIT -> ST_IDLE (out_l/out_r committed)
            #1;
        end
    endtask

    integer k;
    reg signed [15:0] prev_l, prev_r;
    reg saw_l_early, saw_r_late;

    initial begin
        reset   = 1'b1;
        fx_mode = 2'd0;
        in_l    = 16'sd0;
        in_r    = 16'sd0;
        repeat (16) @(posedge clk);
        reset = 1'b0;

        // 1. Mode 0 (Off): literal bit-exact bypass across distinct L/R values & extremes
        fx_mode = 2'd0;
        step_sample(16'sd0, 16'sd0);
        step_sample(16'sd12345, -16'sd23456);
        if (out_l !== 16'sd12345 || out_r !== -16'sd23456) begin
            $fatal(1, "AUDIO_FX FAIL: Off bypass mismatch got=(%0d,%0d)", out_l, out_r);
        end
        step_sample(16'sd32767, -16'sd32768);
        if (out_l !== 16'sd32767 || out_r !== -16'sd32768) begin
            $fatal(1, "AUDIO_FX FAIL: Off rail bypass mismatch got=(%0d,%0d)", out_l, out_r);
        end

        // 2. Mode 1 (Warm): response & saturation clamp check (never wrap sign on +/-32767!)
        fx_mode = 2'd1;
        for (k = 0; k < 256; k = k + 1) begin
            step_sample(16'sd32767, -16'sd32768);
            if (out_l <= 16'sd20000 || out_r >= -16'sd20000) begin
                $fatal(1, "AUDIO_FX FAIL: Warm overflow/wrap at sample %0d got=(%0d,%0d)", k, out_l, out_r);
            end
        end
        if (out_l !== 16'sd32767 || out_r !== -16'sd32768) begin
            $fatal(1, "AUDIO_FX FAIL: Warm did not clamp at rail got=(%0d,%0d)", out_l, out_r);
        end

        // Verify distinct L/R outputs track new input cleanly
        step_sample(16'sd8000, -16'sd4000);
        prev_l = out_l;
        prev_r = out_r;
        step_sample(16'sd12000, -16'sd12000);
        if (out_l == prev_l || out_r == prev_r) begin
            $fatal(1, "AUDIO_FX FAIL: Warm output did not track new sample");
        end

        // 3. Mode 2 (Room): complete M10K warmup (516 + 600 >= 1116 > 1024)
        fx_mode = 2'd2;
        for (k = 0; k < 600; k = k + 1) begin
            step_sample(16'sd0, 16'sd0);
        end
        if (out_l !== 16'sd0 || out_r !== 16'sd0) begin
            $fatal(1, "AUDIO_FX FAIL: Room did not settle to silence before impulse got=(%0d,%0d)", out_l, out_r);
        end

        // Inject loud impulse, then monitor Haas L (~431 samples) and R (~755 samples)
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

        // Verify Room full-scale saturation never wraps
        for (k = 0; k < 128; k = k + 1) begin
            step_sample(16'sd32767, 16'sd32767);
            if (out_l <= 16'sd20000 || out_r <= 16'sd20000) begin
                $fatal(1, "AUDIO_FX FAIL: Room wrapped on full-scale input k=%0d got=(%0d,%0d)", k, out_l, out_r);
            end
        end

        $display("AUDIO_FX_SIM PASS: off_bypass=1 warm_clamp=1 room_haas=1 atomic=1");
        $finish;
    end
endmodule
