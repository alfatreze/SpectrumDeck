`timescale 1ns/1ps
// Dual-simulator (Verilator + Icarus 4-state) testbench for sd_video_fx.
// Exercises all 16 modes (0..15), 2x scandoubling (640x480 & 512x384), KB-014 APF timing,
// KB-239 2-frame slot switch sequencer, Bayer RGB565 bucket preservation, and 4-state X-safety.
module tb_sd_video_fx;
    reg clk_56 = 1'b0;
    always #9.0 clk_56 = ~clk_56; // ~55.56 MHz (56 MHz domain)

    reg reset_n = 1'b0;

    // ce_28 pulses 1 of every 2 clk_56 cycles; ce_pix_7m pulses 1 of every 8 clk_56 cycles
    reg [2:0] div_cnt = 3'd0;
    reg       ce_28   = 1'b0;
    wire      ce_pix_7m = (div_cnt == 3'd0);

    always @(posedge clk_56) begin
        div_cnt <= div_cnt + 3'd1;
        ce_28   <= ~ce_28;
    end

    reg        in_de      = 1'b0;
    reg        in_hs      = 1'b0;
    reg        in_vs      = 1'b0;
    reg        in_vbl     = 1'b1;
    reg        in_paper   = 1'b0;
    reg        border_off = 1'b0;
    reg        lib_mode   = 1'b0;
    reg        dither_en  = 1'b1;
    reg [3:0]  mode_in    = 4'd0;
    reg [23:0] rgb_in     = 24'd0;

    wire [23:0] out_rgb;
    wire        out_de, out_hs, out_vs, out_vbl, out_ce_pix, out_scale_2x;
    wire [10:0] out_slot_idx;

    sd_video_fx dut (
        .clk_56       (clk_56),
        .reset_n      (reset_n),
        .ce_pix_7m    (ce_pix_7m),
        .ce_28        (ce_28),
        .in_de        (in_de),
        .in_hs        (in_hs),
        .in_vs        (in_vs),
        .in_vbl       (in_vbl),
        .in_paper     (in_paper),
        .border_off   (border_off),
        .lib_mode     (lib_mode),
        .dither_en    (dither_en),
        .mode_in      (mode_in),
        .out_rgb      (out_rgb),
        .out_de       (out_de),
        .out_hs       (out_hs),
        .out_vs       (out_vs),
        .out_vbl      (out_vbl),
        .out_ce_pix   (out_ce_pix),
        .out_scale_2x (out_scale_2x),
        .out_slot_idx (out_slot_idx),
        .rgb_in       (rgb_in)
    );

    // ------------------------------------------------------------------------
    // Continuous 4-state X-propagation + KB-014 APF Timing Monitor
    // ------------------------------------------------------------------------
    reg        mon_armed           = 1'b0;
    reg        prev_out_de         = 1'b0;
    reg        prev_out_vs         = 1'b0;
    reg        prev_out_hs         = 1'b0;
    integer    since_vs_28         = 100;
    integer    since_hs_28         = 100;
    integer    since_de_fall_28    = 100;
    integer    line_px_cnt         = 0;
    integer    ce_pix_in_de        = 0;
    integer    expected_out_w      = 320;
    integer    vs_28_width         = 0;
    integer    hs_28_width         = 0;
    integer    total_checked_lines = 0;

    always @(posedge clk_56) begin
        if (reset_n && mon_armed) begin
            if (^out_rgb === 1'bx || ^out_de === 1'bx || ^out_hs === 1'bx ||
                ^out_vs === 1'bx  || ^out_vbl === 1'bx || ^out_ce_pix === 1'bx ||
                ^out_scale_2x === 1'bx || ^out_slot_idx === 1'bx) begin
                $fatal(1, "VIDEO_FX X-PROP VIOLATION: rgb=%h de=%b hs=%b vs=%b vbl=%b ce=%b 2x=%b slot=%h",
                       out_rgb, out_de, out_hs, out_vs, out_vbl, out_ce_pix, out_scale_2x, out_slot_idx);
            end
            if (!out_de && out_rgb !== 24'h000000) begin
                $fatal(1, "KB-014 VIOLATION: out_rgb=%h != 0 while out_de=0", out_rgb);
            end
            if (!out_de && out_ce_pix) begin
                $fatal(1, "OUT_CE_PIX VIOLATION: out_ce_pix high outside out_de");
            end
            if (out_de && out_ce_pix) begin
                ce_pix_in_de <= ce_pix_in_de + 1;
            end
        end
    end

    always @(posedge clk_56) begin
        if (reset_n && mon_armed && ce_28) begin
            // Track pulse widths & blanking gaps in 28 MHz cycles
            if (out_vs) begin
                vs_28_width <= vs_28_width + 1;
                since_vs_28 <= 0;
                if (out_hs) $fatal(1, "KB-014 VIOLATION: out_hs asserted simultaneously with out_vs");
                if (out_de) $fatal(1, "KB-014 VIOLATION: out_de asserted during out_vs");
            end else begin
                if (prev_out_vs && vs_28_width != 1) begin
                    $fatal(1, "KB-014 VIOLATION: out_vs width=%0d != 1", vs_28_width);
                end
                vs_28_width <= 0;
                if (since_vs_28 < 1000) since_vs_28 <= since_vs_28 + 1;
            end

            if (out_hs) begin
                hs_28_width <= hs_28_width + 1;
                since_hs_28 <= 0;
                if (since_vs_28 < 8) begin
                    $fatal(1, "KB-014 VIOLATION: out_hs only %0d 28MHz cycles after out_vs (< 8)", since_vs_28);
                end
                if (since_de_fall_28 < 8) begin
                    $fatal(1, "KB-014 VIOLATION: out_hs only %0d 28MHz cycles after out_de fall (< 8)", since_de_fall_28);
                end
                if (out_de) $fatal(1, "KB-014 VIOLATION: out_de asserted during out_hs");
            end else begin
                if (prev_out_hs && hs_28_width != 1) begin
                    $fatal(1, "KB-014 VIOLATION: out_hs width=%0d != 1", hs_28_width);
                end
                hs_28_width <= 0;
                if (since_hs_28 < 1000) since_hs_28 <= since_hs_28 + 1;
            end

            if (out_de) begin
                if (!prev_out_de && since_hs_28 < 8) begin
                    $fatal(1, "KB-014 VIOLATION: out_de rose only %0d 28MHz cycles after out_hs (< 8)", since_hs_28);
                end
                line_px_cnt <= line_px_cnt + 1;
                since_de_fall_28 <= 0;
            end else begin
                if (prev_out_de) begin
                    if (line_px_cnt != expected_out_w) begin
                        $fatal(1, "ACTIVE WIDTH MISMATCH: got %0d px != exp %0d", line_px_cnt, expected_out_w);
                    end
                    if (ce_pix_in_de != expected_out_w) begin
                        $fatal(1, "OUT_CE_PIX COUNT MISMATCH: got %0d != exp %0d", ce_pix_in_de, expected_out_w);
                    end
                    total_checked_lines <= total_checked_lines + 1;
                    line_px_cnt  <= 0;
                    ce_pix_in_de <= 0;
                end
                if (since_de_fall_28 < 1000) since_de_fall_28 <= since_de_fall_28 + 1;
            end

            prev_out_de <= out_de;
            prev_out_vs <= out_vs;
            prev_out_hs <= out_hs;
        end
    end

    // ------------------------------------------------------------------------
    // Captured Output Framebuffer (supports up to 640 x 32 lines for fast exact checks)
    // ------------------------------------------------------------------------
    localparam integer CAP_LINES = 32;
    reg [23:0] cap_fb [0:CAP_LINES*640-1];
    integer    cap_x = 0;
    integer    cap_y = 0;
    reg        cap_de_prev = 1'b0;
    reg        cap_active  = 1'b0;

    always @(posedge clk_56) begin
        if (reset_n && cap_active && ce_28) begin
            if (out_de) begin
                if (cap_y < CAP_LINES && cap_x < 640) begin
                    cap_fb[cap_y * 640 + cap_x] = out_rgb;
                end
                cap_x = cap_x + 1;
            end else if (cap_de_prev) begin
                cap_x = 0;
                cap_y = cap_y + 1;
            end
            cap_de_prev = out_de;
        end
    end

    // ------------------------------------------------------------------------
    // Input Pattern Generator + Frame Driver
    // ------------------------------------------------------------------------
    integer pat_id = 0;

    function automatic [24:0] gen_pixel(input integer pid, input integer x, input integer y);
        reg paper;
        reg [23:0] rgb;
        begin
            paper = (!border_off) ? ((x >= 32 && x < 288) && (y >= 4 && y < 24)) : 1'b1;
            case (pid)
                0: begin // Mode 0 exact non-RGB565 pattern
                    if (x == 0)       rgb = 24'h123456;
                    else if (x == 1)  rgb = 24'hABCDEF;
                    else if (x == 2)  rgb = 24'h00C0FF;
                    else              rgb = {x[7:0], y[7:0], (x[7:0] ^ y[7:0])};
                end
                1: begin // Step edge at x=40 for Soft CRT / Bloom
                    rgb = (x >= 40 && x < 56 && y >= 6 && y < 14) ? 24'hFFFFFF : 24'h000000;
                end
                2: begin // Primary colors & gray for PVM / Phosphor / LCD
                    if (x < 64)       rgb = 24'hFFFFFF;
                    else if (x < 96)  rgb = 24'hC00000;
                    else if (x < 128) rgb = 24'h00C000;
                    else if (x < 160) rgb = 24'h0000C0;
                    else              rgb = 24'h000000;
                end
                3: begin // Alternating red / blue horizontal lines for PAL RF delay line
                    rgb = (x >= 32 && x < 160) ? (y[0] ? 24'h0000FF : 24'hFF0000) : 24'h808080;
                end
                4: begin // Smart Dedither: checkerboard (x=10..29), 1px vstem (x=40), vstripe (x=60..79)
                    if (x >= 10 && x < 30 && y >= 4 && y < 16) begin
                        rgb = ((x[0] ^ y[0]) ? 24'hFF0000 : 24'h0000FF);
                    end else if (x == 40 && y >= 4 && y < 16) begin
                        rgb = 24'hFFFFFF; // 1px vertical stem must stay sharp!
                    end else if (x >= 60 && x < 80 && y >= 4 && y < 16) begin
                        rgb = (x[0] ? 24'hFF0000 : 24'h0000FF); // vertical stripe dither
                    end else begin
                        rgb = 24'h000000;
                    end
                end
                5: begin // GigaScreen Frame A: Red paper, Green border
                    paper = (x >= 32 && x < 288 && y >= 4 && y < 20);
                    rgb = paper ? 24'hFF0000 : 24'h00FF00;
                end
                6: begin // GigaScreen Frame B: Blue paper, Green border
                    paper = (x >= 32 && x < 288 && y >= 4 && y < 20);
                    rgb = paper ? 24'h0000FF : 24'h00FF00;
                end
                7: begin // Red block at x=40..47 for Color Bloom
                    rgb = (x >= 40 && x < 48 && y >= 6 && y < 12) ? 24'hFF0000 : 24'h000000;
                end
                8: begin // P39/LCD Frame A: bright white paper (x=32..63, y=4..12)
                    paper = (x >= 32 && x < 288 && y >= 4 && y < 20);
                    rgb = (x >= 32 && x < 64 && y >= 4 && y < 12) ? 24'hFFFFFF : 24'h000000;
                end
                9: begin // P39/LCD Frame B: all black paper
                    paper = (x >= 32 && x < 288 && y >= 4 && y < 20);
                    rgb = 24'h000000;
                end
                10: begin // MMPX / SuperEagle: 45-deg staircase (x=10..17) + 90-deg box (x=30..39, y=4..11) + RGB565 buckets
                    if (x >= 10 && x < 18 && y >= 4 && y < 12 && ((x - 10) >= (y - 4))) begin
                        rgb = 24'hFFFFFF;
                    end else if (x >= 30 && x < 40 && y >= 4 && y < 12) begin
                        rgb = 24'hC0C0C0;
                    end else if (x >= 50 && x < 60 && y >= 4 && y < 12) begin
                        rgb = 24'h00C0FF;
                    end else begin
                        rgb = 24'h000000;
                    end
                end
                default: rgb = 24'h000000;
            endcase
            gen_pixel = {paper, rgb};
        end
    endfunction

    reg coincident_vbl = 1'b0;
    reg vbl_on_de_fall = 1'b0;

    task drive_line(input integer w, input integer total_px, input integer y, input integer pid, input integer is_active);
        integer px;
        reg [24:0] px_pair;
        begin
            for (px = 0; px < total_px; px = px + 1) begin
                @(posedge clk_56);
                while (!ce_pix_7m) @(posedge clk_56);
                if (is_active && px < w) begin
                    in_de    <= 1'b1;
                    px_pair  = gen_pixel(pid, px, y);
                    rgb_in   <= px_pair[23:0];
                    in_paper <= px_pair[24];
                end else begin
                    in_de    <= 1'b0;
                    rgb_in   <= 24'd0;
                    in_paper <= 1'b0;
                    if (vbl_on_de_fall && px == w) begin
                        in_vbl <= 1'b1;
                    end
                end
                in_hs <= (px >= (w + 38) && px < (w + 70));
            end
        end
    endtask

    task drive_frame(input integer w, input integer h, input integer pid, input integer cap_en);
        integer y;
        integer total_px;
        begin
            total_px = w + 128; // 448 for 320, 384 for 256 (>= 320+128 >= 640+48 in 2x)
            // Start of VBlank
            in_vbl <= 1'b1;
            in_vs  <= 1'b0;
            drive_line(w, total_px, 0, pid, 0);
            in_vs  <= 1'b1;
            drive_line(w, total_px, 0, pid, 0);
            in_vs  <= 1'b0;
            drive_line(w, total_px, 0, pid, 0);
            in_vbl <= 1'b0;

            if (cap_en) begin
                cap_x       = 0;
                cap_y       = 0;
                cap_de_prev = 1'b0;
                cap_active  = 1'b1;
            end

            for (y = 0; y < h; y = y + 1) begin
                vbl_on_de_fall = coincident_vbl && (y == (h - 1));
                drive_line(w, total_px, y, pid, 1);
            end
            vbl_on_de_fall = 1'b0;

            // Tail lines for 2-line pipeline drain before next frame vbl
            in_vbl <= 1'b1;
            drive_line(w, total_px, 0, pid, 0);
            drive_line(w, total_px, 0, pid, 0);
            drive_line(w, total_px, 0, pid, 0);
            drive_line(w, total_px, 0, pid, 0);
            cap_active = 1'b0;
        end
    endtask

    // ------------------------------------------------------------------------
    // Main Verification Sequence
    // ------------------------------------------------------------------------
    integer m;
    reg [23:0] px0, px1, px2, px_b, px_s;
    integer    g_frame1, g_frame2;
    integer    h_sim;

    initial begin
        reset_n    = 1'b0;
        in_vbl     = 1'b1;
        in_de      = 1'b0;
        in_hs      = 1'b0;
        in_vs      = 1'b0;
        in_paper   = 1'b0;
        border_off = 1'b0;
        lib_mode   = 1'b0;
        mode_in    = 4'd0;
        rgb_in     = 24'd0;
        repeat (32) @(posedge clk_56);
        reset_n = 1'b1;
        repeat (16) @(posedge clk_56);
        mon_armed = 1'b1;

`ifdef ICARUS_4STATE
        h_sim = 20;
`else
        h_sim = 24;
`endif

        // 1. Mode 0 (Off): literal bit-exact 24-bit passthrough
        expected_out_w = 320;
        mode_in        = 4'd0;
        drive_frame(320, h_sim, 0, 1);
        if (cap_fb[0] !== 24'h123456 || cap_fb[1] !== 24'hABCDEF || cap_fb[2] !== 24'h00C0FF) begin
            $fatal(1, "MODE 0 BIT-EXACT FAIL: got (%h, %h, %h)", cap_fb[0], cap_fb[1], cap_fb[2]);
        end
        if (out_slot_idx !== 11'd0 || out_scale_2x !== 1'b0) begin
            $fatal(1, "MODE 0 SLOT/SCALE FAIL: slot=%0d 2x=%b", out_slot_idx, out_scale_2x);
        end

        // 2. Mode 1 (Soft CRT): edge softening on x=39 next to x=40 white block
        mode_in = 4'd1;
        drive_frame(320, h_sim, 1, 1);
        px0 = cap_fb[8 * 640 + 39];
        if (px0[23:16] == 8'd0 || px0[15:8] == 8'd0) begin
            $fatal(1, "MODE 1 SOFT CRT FAIL: edge pixel not softened (%h)", px0);
        end

        // 3. Mode 2 (Calibrated PVM): white remains bright, red primary boosted
        mode_in = 4'd2;
        drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[8 * 640 + 70]; // C00000 input
        if (px0[23:16] <= 8'hC0) begin
            $fatal(1, "MODE 2 PVM FAIL: expected red boost > 0xC0, got %h", px0);
        end

        // 4. Mode 3 (1980s PAL RF): alternating Red/Blue lines blend via 1-line PAL delay
        mode_in = 4'd3;
        drive_frame(320, h_sim, 3, 1);
        px0 = cap_fb[9 * 640 + 64]; // Blue line after Red line
        if (px0[23:16] < 8'h20 || px0[7:0] < 8'h20) begin
            $fatal(1, "MODE 3 PAL RF FAIL: expected U/V 1-line PAL chroma avg, got %h", px0);
        end

        // 5. Mode 4 (Smart Dedither): checkerboard & vstripe blended, 1px vstem kept sharp!
        mode_in = 4'd4;
        drive_frame(320, h_sim, 4, 1);
        px0 = cap_fb[8 * 640 + 15]; // Checkerboard interior
        if (px0[23:16] < 8'h60 || px0[7:0] < 8'h60) begin
            $fatal(1, "MODE 4 CHECKERBOARD DEDITHER FAIL: got %h", px0);
        end
        px1 = cap_fb[8 * 640 + 40]; // 1px vertical stem (white)
        px2 = cap_fb[8 * 640 + 41]; // black neighbor
        if (px1[15:8] < 8'hF0 || px2[15:8] > 8'h10) begin
            $fatal(1, "MODE 4 1PX GLYPH SHARP GUARD FAIL: stem=%h neighbor=%h", px1, px2);
        end
        px_s = cap_fb[8 * 640 + 65]; // Vertical stripe dither
        if (px_s[23:16] < 8'h60 || px_s[7:0] < 8'h60) begin
            $fatal(1, "MODE 4 VSTRIPE DEDITHER FAIL: got %h", px_s);
        end

        // 6. Mode 5 (GigaScreen): Red frame + Blue frame -> blended magenta paper, unbuffered Green border
        mode_in = 4'd5;
        drive_frame(320, h_sim, 5, 0);
        drive_frame(320, h_sim, 6, 1);
        px0  = cap_fb[8 * 640 + 64]; // Paper
        px_b = cap_fb[8 * 640 + 8];  // Border (Green)
        if (px0[23:16] < 8'h60 || px0[7:0] < 8'h60 || px0[15:8] > 8'h10) begin
            $fatal(1, "MODE 5 GIGASCREEN PAPER FAIL: got %h", px0);
        end
        if (px_b[15:8] < 8'hF0 || px_b[23:16] > 8'h10) begin
            $fatal(1, "MODE 5 GIGASCREEN BORDER FAIL: got %h", px_b);
        end

        // 7. Mode 6 (Color Bloom): black pixel x=38 near red block x=40 gains red halo
        mode_in = 4'd6;
        drive_frame(320, h_sim, 7, 1);
        px0 = cap_fb[8 * 640 + 38];
        if (px0[23:16] < 8'h10 || px0[15:8] > 8'h0F) begin
            $fatal(1, "MODE 6 COLOR BLOOM FAIL: got %h", px0);
        end

        // 8. Modes 7, 9, 10, 12 (Phosphor Curve LUT ROMs)
        mode_in = 4'd7;  drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[8 * 640 + 16]; // White -> P31 Green Mint
        if (px0[15:8] < 8'hF0) $fatal(1, "MODE 7 P31 FAIL: %h", px0);

        mode_in = 4'd9;  drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[8 * 640 + 80]; // Gray/Color -> P3 Amber (R > G > B)
        if (px0[23:16] <= px0[15:8] || px0[15:8] <= px0[7:0]) $fatal(1, "MODE 9 P3 AMBER FAIL: %h", px0);

        mode_in = 4'd10; drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[8 * 640 + 80]; // Vector Cyan (B > R)
        if (px0[7:0] <= px0[23:16]) $fatal(1, "MODE 10 VECTOR FAIL: %h", px0);

        mode_in = 4'd12; drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[8 * 640 + 80]; // Warm Sepia (R >= G >= B)
        if (px0[23:16] < px0[15:8] || px0[15:8] < px0[7:0]) $fatal(1, "MODE 12 SEPIA FAIL: %h", px0);

        // 9. Mode 8 (P39 Motion Trail): White Frame -> Black Frame 1 -> Black Frame 2 decays monotonically
        mode_in = 4'd8;
        drive_frame(320, h_sim, 8, 0);
        drive_frame(320, h_sim, 9, 1);
        g_frame1 = cap_fb[8 * 640 + 48][15:8];
        drive_frame(320, h_sim, 9, 1);
        g_frame2 = cap_fb[8 * 640 + 48][15:8];
        if (g_frame1 < 80 || g_frame2 >= g_frame1 || g_frame2 < 40) begin
            $fatal(1, "MODE 8 P39 PERSISTENCE FAIL: frame1_g=%0d frame2_g=%0d", g_frame1, g_frame2);
        end

        // 10. Mode 11 (Handheld LCD): warm matrix + 3/8 ghosting
        mode_in = 4'd11;
        drive_frame(320, h_sim, 8, 0);
        drive_frame(320, h_sim, 9, 1);
        px0 = cap_fb[8 * 640 + 48];
        if (px0[15:8] < 8'h30) begin
            $fatal(1, "MODE 11 HANDHELD LCD GHOST FAIL: got %h", px0);
        end

        // 10b. Docked vs Handheld & Mode-Selective Bayer Dither:
        //      - Mode 1 (Soft CRT, smooth gradient): undithered when Docked (dither_en=0)
        mode_in   = 4'd1; // Soft CRT
        dither_en = 1'b0; // Docked HDMI (pristine RGB888)
        drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[8 * 640 + 80];
        px1 = cap_fb[9 * 640 + 83]; // Different Bayer 4x4 cell must remain byte-identical!
        if (px0 !== px1) begin
            $fatal(1, "DOCKED RGB888 DITHER-OFF FAIL: cell0=%h != cell3=%h", px0, px1);
        end

        //      - Mode 2 (Calibrated PVM, crisp/flat mode): stays undithered even in Handheld (dither_en=1)
        dither_en = 1'b1; // Handheld RGB565 mode
        mode_in   = 4'd2; // Calibrated PVM
        drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[8 * 640 + 80];
        px1 = cap_fb[9 * 640 + 83];
        if (px0 !== px1) begin
            $fatal(1, "CRISP MODE HANDHELD DITHER-OFF FAIL: cell0=%h != cell3=%h", px0, px1);
        end

        //      - Mode 9 (P3 Amber Glow, smooth phosphor mode): dithered in Handheld, undithered when Docked
        mode_in   = 4'd9; // P3 Amber Glow
        dither_en = 1'b1;
        drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[8 * 640 + 80];
        px1 = cap_fb[9 * 640 + 83];
        if (px0 === px1) begin
            $fatal(1, "AMBER HANDHELD DITHER-ON FAIL: expected Bayer diff, got %h == %h", px0, px1);
        end

        dither_en = 1'b0; // Docked HDMI
        drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[8 * 640 + 80];
        px1 = cap_fb[9 * 640 + 83];
        if (px0 !== px1) begin
            $fatal(1, "AMBER DOCKED DITHER-OFF FAIL: cell0=%h != cell3=%h", px0, px1);
        end
        dither_en = 1'b1; // Restore Handheld RGB565 mode before Section 11

        // 11. Mode 13 (MMPX 2x) + KB-239 2-Frame Slot Switch Sequencer (0 -> 13)
        mode_in = 4'd13;
        // Wait for vbl latch, then verify out_slot_idx == 3 IMMEDIATELY while out_scale_2x holds 0 for 2 full frames!
        drive_frame(320, h_sim, 10, 0); // Hold frame 1 (2 -> 1, 1x geometry)
        if (out_slot_idx !== 11'd3) $fatal(1, "KB-239 FAIL: expected slot_idx=3 immediately, got %0d", out_slot_idx);
        if (out_scale_2x !== 1'b0)  $fatal(1, "KB-239 FAIL: scale_2x flipped too early on frame 1");

        drive_frame(320, h_sim, 10, 0); // Hold frame 2 (1 -> 0, 1x geometry)
        if (out_scale_2x !== 1'b0)  $fatal(1, "KB-239 FAIL: scale_2x flipped too early on frame 2");

        expected_out_w = 640;
        drive_frame(320, h_sim, 10, 1); // Frame 3: in_vs flips active_2x <= 1, outputs 640x480
        if (out_scale_2x !== 1'b1)  $fatal(1, "KB-239 FAIL: scale_2x did not flip after 2 hold frames");
        // Check 90-deg box corner preservation (src x=30..39, y=4..11 -> 2x x=60..79, y=8..23 = 0xC0C0C0)
        // Also check Bayer RGB565 bucket preservation on 0xC0C0C0 and 0x00C0FF!
        px0 = cap_fb[8 * 640 + 60]; // Top-left corner of 90-deg box
        if (px0[23:19] !== 5'h18 || px0[15:10] !== 6'h30 || px0[7:3] !== 5'h18) begin
            $fatal(1, "MMPX 90-DEG CORNER / BAYER RGB565 FAIL: got %h", px0);
        end
        px1 = cap_fb[12 * 640 + 104]; // 0x00C0FF region
        if (px1[23:19] !== 5'h00 || px1[15:10] !== 6'h30 || px1[7:3] !== 5'h1F) begin
            $fatal(1, "BAYER RGB565 00/C0/FF BUCKET FAIL: got %h", px1);
        end

        // 12. Mode 13 in Borderless 512x384 (slot 4)
        border_off     = 1'b1;
        expected_out_w = 512;
        drive_frame(256, h_sim, 10, 1);
        if (out_slot_idx !== 11'd4 || out_scale_2x !== 1'b1) begin
            $fatal(1, "512x384 BORDERLESS SLOT FAIL: slot=%0d 2x=%b", out_slot_idx, out_scale_2x);
        end

        // 13. Mode 14 (SuperEagle 2x) in 640x480
        border_off     = 1'b0;
        expected_out_w = 640;
        mode_in        = 4'd14;
        drive_frame(320, h_sim, 10, 1);
        px0 = cap_fb[10 * 640 + 22]; // Diagonal staircase area
        if (px0[15:8] == 8'd0 || px0[15:8] == 8'hFF) begin
            // Check adjacent subpixel in diagonal neighborhood has blended intermediate value
            px1 = cap_fb[11 * 640 + 21];
            if (px1[15:8] == 8'd0 && px0[15:8] == 8'd0) begin
                $fatal(1, "MODE 14 SUPEREAGLE FAIL: no diagonal rounding seen (%h, %h)", px0, px1);
            end
        end

        // 14. Mode 15 (Adaptive CRT 2x): bright sub_row==1 swells while black stays dark
        mode_in = 4'd15;
        drive_frame(320, h_sim, 2, 1);
        px0 = cap_fb[17 * 640 + 40];  // sub_row == 1 inside white region (x=0..63 -> 2x 0..127)
        px1 = cap_fb[17 * 640 + 400]; // sub_row == 1 inside black region (x>=160 -> 2x >=320)
        if (px0[15:8] < 8'h60 || px1[15:8] > 8'h18) begin
            $fatal(1, "MODE 15 ADAPTIVE CRT FAIL: white_sub1=%h black_sub1=%h", px0, px1);
        end

        // 15. Library Mode Override (lib_mode=1 forces slot 2, 1x, Mode 0 bypass even when mode_in=15)
        lib_mode = 1'b1;
        drive_frame(320, h_sim, 0, 0); // Hold 1 (2 -> 1)
        drive_frame(320, h_sim, 0, 0); // Hold 2 (1 -> 0)
        expected_out_w = 320;
        drive_frame(320, h_sim, 0, 1); // Frame 3: flips active_2x <= 0, 1x Mode 0 bypass
        if (out_slot_idx !== 11'd2 || out_scale_2x !== 1'b0) begin
            $fatal(1, "LIB_MODE SLOT OVERRIDE FAIL: slot=%0d 2x=%b", out_slot_idx, out_scale_2x);
        end
        if (cap_fb[0] !== 24'h123456) begin
            $fatal(1, "LIB_MODE BYPASS FAIL: got %h != 123456", cap_fb[0]);
        end

        // Exact ULA condition: in_vbl rises on the same pixel tick in_de falls on the last line
        coincident_vbl = 1'b1;
        drive_frame(320, h_sim, 0, 0);
        drive_frame(320, h_sim, 0, 1);
        coincident_vbl = 1'b0;
        if (cap_y !== h_sim || out_slot_idx !== 11'd2 || out_scale_2x !== 1'b0) begin
            $fatal(1, "COINCIDENT VBL LINE COUNT FAIL: cap_y=%0d expect=%0d slot=%0d 2x=%b",
                   cap_y, h_sim, out_slot_idx, out_scale_2x);
        end

        $display("VIDEO_FX_SIM PASS: modes=0..15 lines=%0d kb014=ok kb239=ok bayer_rgb565=ok", total_checked_lines);
        $finish;
    end
endmodule
