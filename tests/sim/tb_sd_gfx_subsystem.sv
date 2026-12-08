`timescale 1ns/1ps
// Dual-simulator (Verilator + Icarus 4-state) integration testbench for sd_gfx_subsystem.
// Models physical 256 KB AS6C2016-55BIN async SRAM (bus-contention & write-pulse assertions),
// core_top clk_sys/clk_56/clk_pico/ce_7mp/ce_pix_7m phase, MMIO + 2 KB ring + 256-RGB palette,
// off-screen BLIT_READY read-back, atomic vblank swaps, and full 320x240 golden pixel verification.
module tb_sd_gfx_subsystem;
    // Exact 112 MHz / 56 MHz / 14 MHz non-coincident edges at 1ns/1ps
    reg clk_sys  = 1'b0;
    reg clk_56   = 1'b0;
    reg clk_pico = 1'b0;
    always #4.5  clk_sys  = ~clk_sys;
    always #9.0  clk_56   = ~clk_56;
    always #36.0 clk_pico = ~clk_pico;

    reg reset_n = 1'b0;
    wire pico_reset_n, gfx_56_reset_n;
    reset_release u_pico_rst(.clk(clk_pico), .async_reset_n(reset_n), .reset_n(pico_reset_n));
    reset_release u_gfx_rst (.clk(clk_56),   .async_reset_n(reset_n), .reset_n(gfx_56_reset_n));

    // Replicate exact core_top ce_7mp -> ce_pix_7m phase relationship
    reg [3:0] sys_cnt = 4'd0;
    reg       ce_7mp  = 1'b0;
    always @(posedge clk_sys) begin
        sys_cnt <= sys_cnt + 4'd1;
        ce_7mp  <= (sys_cnt == 4'd15);
    end

    reg [1:0] p_d = 2'b00;
    reg       ce_7mp_s1 = 1'b0;
    always @(posedge clk_sys) begin
        p_d       <= {p_d[0], ce_7mp};
        ce_7mp_s1 <= |p_d;
    end

    reg p1 = 1'b0;
    reg ce_pix_7m = 1'b0;
    always @(posedge clk_56) begin
        p1        <= ce_7mp_s1;
        ce_pix_7m <= p1;
    end

    // Replicate exact ULA-128 320x240 bordered active window (456 x 311 total)
    reg [8:0] hc = 9'd0;
    reg [8:0] vc = 9'd0;
    reg       phblank = 1'b0;
    reg       pvblank = 1'b0;
    reg       hbl = 1'b0;
    reg       vbl = 1'b0;
    wire      de  = ~(hbl | vbl);

    reg [23:0] guest_rgb = 24'h112233;
    reg        scale_2x  = 1'b0;
    wire [1:0] committed_mode;

    always @(posedge clk_sys) begin
        if (ce_7mp) begin : blk_ula
            reg [8:0] hc_n, vc_n;
            if (hc == 9'd455) begin
                hc_n = 9'd0;
                vc_n = (vc == 9'd310) ? 9'd0 : (vc + 9'd1);
            end else begin
                hc_n = hc + 9'd1;
                vc_n = vc;
            end
            hc <= hc_n;
            vc <= vc_n;
            if (hc_n == 9'd302) phblank <= 1'b1;
            else if (hc_n == 9'd438) phblank <= 1'b0;
            if (committed_mode == 2'd1) begin
                if (vc_n == 9'd236 && hc_n == 9'd302) pvblank <= 1'b1;
                else if (vc_n == 9'd259 && hc_n == 9'd302) pvblank <= 1'b0;
            end else begin
                if (vc_n == 9'd215 && hc_n == 9'd302) pvblank <= 1'b1;
                else if (vc_n == 9'd286 && hc_n == 9'd302) pvblank <= 1'b0;
            end
        end
    end

    always @(posedge clk_56) begin
        if (ce_pix_7m) begin
            hbl       <= phblank;
            vbl       <= pvblank;
            guest_rgb <= {hc[7:0], vc[7:0], (hc[7:0] ^ vc[7:0])};
        end
    end

    // PicoRV32 MMIO master signals driven by test tasks
    reg         mmio_selected = 1'b0;
    reg  [31:0] mmio_addr     = 32'd0;
    reg  [31:0] mmio_wdata    = 32'd0;
    reg  [3:0]  mmio_wstrb    = 4'd0;
    wire        mmio_ready;
    wire [31:0] mmio_rdata;

    wire [23:0] comp_rgb;

    // Physical 256 KB Async SRAM pins + timing/contention protocol checker
    wire [16:0] sram_a;
    wire [15:0] sram_dq_out;
    wire        sram_dq_oe;
    wire [15:0] sram_dq_in;
    wire        sram_oe_n, sram_we_n, sram_ub_n, sram_lb_n;

    reg [15:0] sram_mem [0:131071];
    integer i;
    initial begin
        for (i = 0; i < 131072; i = i + 1) begin
            sram_mem[i] = 16'h0000;
        end
    end

    // Behavioral async SRAM + strict physical checks (sampled during active OE# window)
    reg [15:0] sram_dq_reg = 16'hAAAA;
    assign sram_dq_in = sram_dq_reg;

    reg  prev_we_n = 1'b1;
    time we_fall_t = 0;

    always @(posedge clk_56) begin
        if (!sram_oe_n && sram_we_n) begin
            sram_dq_reg <= {
                (!sram_ub_n ? sram_mem[sram_a][15:8] : 8'hFF),
                (!sram_lb_n ? sram_mem[sram_a][7:0]  : 8'hFF)
            };
        end else begin
            sram_dq_reg <= 16'hAAAA;
        end
    end

    always @(posedge clk_56) begin
        if (gfx_56_reset_n) begin
            if (!sram_oe_n && sram_dq_oe) begin
                $fatal(1, "SRAM PROTOCOL VIOLATION: OE# low while FPGA dq_oe high!");
            end
            if (!sram_we_n && (!sram_dq_oe || !sram_oe_n)) begin
                $fatal(1, "SRAM PROTOCOL VIOLATION: WE# active without dq_oe or while OE# low!");
            end
        end
    end

    always @(posedge clk_56) begin
        prev_we_n <= sram_we_n;
        if (prev_we_n && !sram_we_n) begin
            we_fall_t <= $time;
        end else if (!prev_we_n && sram_we_n && gfx_56_reset_n) begin
            if (($time - we_fall_t) < 40) begin
                $fatal(1, "SRAM TIMING VIOLATION: WE# pulse width %0t ns < 40 ns!", ($time - we_fall_t));
            end
            if (!sram_lb_n) sram_mem[sram_a][7:0]  <= sram_dq_out[7:0];
            if (!sram_ub_n) sram_mem[sram_a][15:8] <= sram_dq_out[15:8];
        end
    end

    // Optional 28 MHz 2x mux inputs for scale_2x == 1 check
    reg        use_2x_drv  = 1'b0;
    reg        de_2x       = 1'b0;
    reg        vbl_2x      = 1'b0;
    reg        ce_pix_2x   = 1'b0;
    reg [23:0] guest_2x    = 24'd0;

    wire       dut_de      = use_2x_drv ? de_2x     : de;
    wire       dut_vbl     = use_2x_drv ? vbl_2x    : vbl;
    wire       dut_ce_pix  = use_2x_drv ? ce_pix_2x : ce_pix_7m;
    wire [23:0] dut_guest  = use_2x_drv ? guest_2x  : guest_rgb;

    sd_gfx_subsystem dut (
        .clk_pico       (clk_pico),
        .pico_reset_n   (pico_reset_n),
        .clk_56         (clk_56),
        .gfx_56_reset_n (gfx_56_reset_n),
        .selected       (mmio_selected),
        .addr           (mmio_addr),
        .wdata          (mmio_wdata),
        .wstrb          (mmio_wstrb),
        .ready          (mmio_ready),
        .rdata          (mmio_rdata),
        .de             (dut_de),
        .vbl            (dut_vbl),
        .ce_pix_7m      (dut_ce_pix),
        .scale_2x       (scale_2x),
        .guest_rgb      (dut_guest),
        .comp_rgb       (comp_rgb),
        .committed_mode (committed_mode),
        .sram_a         (sram_a),
        .sram_dq_out    (sram_dq_out),
        .sram_dq_oe     (sram_dq_oe),
        .sram_dq_in     (sram_dq_in),
        .sram_oe_n      (sram_oe_n),
        .sram_we_n      (sram_we_n),
        .sram_ub_n      (sram_ub_n),
        .sram_lb_n      (sram_lb_n)
    );

    // ---- MMIO bus helper tasks (clk_pico domain) ----
    task mmio_write(input [31:0] addr, input [31:0] data);
        integer guard;
        begin
            @(negedge clk_pico);
            mmio_selected = 1'b1;
            mmio_addr     = addr;
            mmio_wdata    = data;
            mmio_wstrb    = 4'hF;
            guard = 0;
            @(posedge clk_pico);
            while (!mmio_ready && guard < 1000) begin
                guard = guard + 1;
                @(posedge clk_pico);
            end
            if (!mmio_ready) $fatal(1, "MMIO write timeout at %h", addr);
            @(negedge clk_pico);
            mmio_selected = 1'b0;
            mmio_wstrb    = 4'd0;
        end
    endtask

    task mmio_read(input [31:0] addr, output [31:0] val);
        integer guard;
        begin
            @(negedge clk_pico);
            mmio_selected = 1'b1;
            mmio_addr     = addr;
            mmio_wdata    = 32'd0;
            mmio_wstrb    = 4'd0;
            guard = 0;
            @(posedge clk_pico);
            while (!mmio_ready && guard < 1000) begin
                guard = guard + 1;
                @(posedge clk_pico);
            end
            if (!mmio_ready) $fatal(1, "MMIO read timeout at %h", addr);
            val = mmio_rdata;
            @(negedge clk_pico);
            mmio_selected = 1'b0;
        end
    endtask

    task push_cmd(
        input [5:0]  idx,
        input [7:0]  opcode,
        input [7:0]  flags,
        input [7:0]  color,
        input [7:0]  buf_id,
        input [15:0] x,
        input [15:0] y,
        input [15:0] w,
        input [15:0] h,
        input [31:0] src_addr,
        input [15:0] src_stride,
        input [31:0] src_bytes,
        input [31:0] seq
    );
        reg [31:0] base;
        begin
            base = 32'h7000_1000 + ({26'd0, idx} << 5);
            mmio_write(base + 32'h00, {buf_id, color, flags, opcode});
            mmio_write(base + 32'h04, {y, x});
            mmio_write(base + 32'h08, {h, w});
            mmio_write(base + 32'h0C, src_addr);
            mmio_write(base + 32'h10, {16'd0, src_stride});
            mmio_write(base + 32'h14, src_bytes);
            mmio_write(base + 32'h18, seq);
            mmio_write(base + 32'h1C, 32'd0);
        end
    endtask

    // ---- Independent Golden Framebuffer Oracle (1D for fast Icarus + Verilator elaboration) ----
    reg [7:0]  golden_pix  [0:92159];
    reg        golden_mask [0:92159];
    reg [23:0] golden_pal  [0:255];

    task golden_fill(input integer x0, input integer y0, input integer w, input integer h,
                     input [7:0] c, input integer m_op);
        integer yy, xx, idx;
        begin
            for (yy = y0; yy < y0 + h && yy < 288; yy = yy + 1) begin
                for (xx = x0; xx < x0 + w && xx < 320; xx = xx + 1) begin
                    idx = yy * 320 + xx;
                    golden_pix[idx] = c;
                    if (m_op == 1) golden_mask[idx] = 1'b1;
                    else if (m_op == 2) golden_mask[idx] = 1'b0;
                end
            end
        end
    endtask

    // Scanout frame checker running continuously at hardware ce_7mp output edge
    reg        verify_frame_en = 1'b0;
    reg [1:0]  verify_mode     = 2'd0;
    integer    scan_px         = 0;
    integer    scan_py         = 0;
    reg        scan_de_prev    = 1'b0;
    integer    checked_pixels  = 0;
    integer    frames_checked  = 0;

    always @(posedge clk_sys) begin
        if (ce_7mp && gfx_56_reset_n && verify_frame_en) begin
            if (^comp_rgb === 1'bx) begin
                $fatal(1, "X-PROP VIOLATION: comp_rgb has X/Z bits: %h", comp_rgb);
            end
            if (!de) begin
                if (comp_rgb !== 24'h000000) begin
                    $fatal(1, "KB-014 VIOLATION: comp_rgb=%h != 0 outside DE (py=%0d)", comp_rgb, scan_py);
                end
                if (scan_de_prev) begin
                    if (scan_px != 320) begin
                        $fatal(1, "ACTIVE WIDTH MISMATCH on line %0d: got %0d px != 320", scan_py, scan_px);
                    end
                    scan_px = 0;
                    if (scan_py == ((verify_mode == 2'd1) ? 287 : 239)) begin
                        scan_py = 0;
                        frames_checked = frames_checked + 1;
                    end else begin
                        scan_py = scan_py + 1;
                    end
                end
            end else begin : blk_chk_px
                reg [23:0] exp_rgb;
                integer    gidx;
                if (scan_px >= 320 || scan_py >= ((verify_mode == 2'd1) ? 288 : 240)) begin
                    $fatal(1, "ACTIVE WINDOW OVERRUN: (%0d,%0d)", scan_px, scan_py);
                end
                gidx = scan_py * 320 + scan_px;
                if (verify_mode == 2'd1) begin
                    exp_rgb = golden_pal[golden_pix[gidx]];
                end else if (verify_mode == 2'd2) begin
                    if (golden_mask[gidx]) begin
                        if (golden_pix[gidx] == 8'd12) begin
                            exp_rgb = {
                                {2'b00, guest_rgb[23:18]} + {4'b0000, guest_rgb[23:20]},
                                {2'b00, guest_rgb[15:10]} + {4'b0000, guest_rgb[15:12]},
                                {2'b00, guest_rgb[7:2]}   + {4'b0000, guest_rgb[7:4]}
                            };
                        end else begin
                            exp_rgb = golden_pal[golden_pix[gidx]];
                        end
                    end else begin
                        exp_rgb = guest_rgb;
                    end
                end else begin
                    exp_rgb = guest_rgb;
                end
                if (comp_rgb !== exp_rgb) begin
                    $fatal(1, "PIXEL MISMATCH mode=%0d at (%0d,%0d): got=%h exp=%h (idx=%0d mask=%b)",
                           verify_mode, scan_px, scan_py, comp_rgb, exp_rgb,
                           golden_pix[gidx], golden_mask[gidx]);
                end
                scan_px = scan_px + 1;
                checked_pixels = checked_pixels + 1;
            end
            scan_de_prev = de;
        end
    end

    // ---- Main Verification Sequence ----
    reg [31:0] rval;
    integer    k, row, col, guard;
    reg [5:0]  pidx;
    reg [7:0]  tile_pix, glyph_row;

    initial begin
        pidx = 6'd0;
        #200;
        reset_n = 1'b1;
        wait (pico_reset_n && gfx_56_reset_n);
        repeat (16) @(posedge clk_pico);

        // 1. Check signature, version, initial GUEST mode, zero underflows
        mmio_read(32'h7000_0000, rval);
        if (rval !== 32'h5344_4731) $fatal(1, "Bad signature: %h", rval);
        mmio_read(32'h7000_0004, rval);
        if (rval !== 32'h0001_0000) $fatal(1, "Bad version: %h", rval);
        mmio_read(32'h7000_0038, rval);
        if (rval !== 32'd0) $fatal(1, "Expected initial GUEST mode 0, got %0d", rval);
        mmio_read(32'h7000_0030, rval);
        if (rval !== 32'd0) $fatal(1, "Expected 0 initial underflows, got %0d", rval);

        // 2. Upload 256-entry RGB888 palette to inactive bank
        for (k = 0; k < 256; k = k + 1) begin
            golden_pal[k] = {k[7:0], (8'hFF - k[7:0]), {k[3:0], k[7:4]}};
            mmio_write(32'h7000_2000 + (k * 4), {8'd0, golden_pal[k]});
        end

        // 3. Test out-of-staging CPU write rejection + clear
        mmio_write(32'h7000_0040, 32'h0000_0000);
        mmio_write(32'h7000_0044, 32'hDEAD_BEEF);
        mmio_read(32'h7000_000C, rval);
        if (rval[7:0] !== 8'h06) $fatal(1, "Expected ERR_RANGE (0x06), got %h", rval);
        mmio_write(32'h7000_000C, 32'h1);
        mmio_read(32'h7000_000C, rval);
        if (rval !== 32'd0) $fatal(1, "Error did not clear: %h", rval);

        // 4. Upload 16x16 indexed tile (0x32A00..0x32AFF) and 8x8 mono glyph (0x32C00..0x32C07) via SRAM_DATA16
        mmio_write(32'h7000_0040, 32'h0003_2A00);
        for (k = 0; k < 128; k = k + 1) begin : blk_st_tile
            integer idx0, idx1;
            idx0 = 32 + ((k * 2) & 7'h7F);
            idx1 = 32 + ((k * 2 + 1) & 7'h7F);
            mmio_write(32'h7000_0044, {16'd0, idx1[7:0], idx0[7:0]});
        end
        mmio_write(32'h7000_0040, 32'h0003_2C00);
        // Checker/diagonal 8x8 1-bit glyph (bit 0 = leftmost)
        mmio_write(32'h7000_0044, 32'h0000_AA55);
        mmio_write(32'h7000_0044, 32'h0000_3CC3);
        mmio_write(32'h7000_0044, 32'h0000_0FF0);
        mmio_write(32'h7000_0044, 32'h0000_8118);

        // 5. Submit command ring batch & mirror into golden oracle
        // 5a: FILL_RECT full 320x288 background color=1, mask=set (1)
        push_cmd(pidx, 8'd1, 8'd1, 8'd1, 8'hFF, 16'd0, 16'd0, 16'd320, 16'd288, 32'd0, 16'd0, 32'd0, 32'd1);
        pidx = pidx + 6'd1;
        golden_fill(0, 0, 320, 288, 8'd1, 1);

        // 5b: Clipped FILL_RECT at (310, 278, 20, 20) -> clips to (310..319, 278..287), tests 9-bit y>255, color=2, mask=set
        push_cmd(pidx, 8'd1, 8'd1, 8'd2, 8'hFF, 16'd310, 16'd278, 16'd20, 16'd20, 32'd0, 16'd0, 32'd0, 32'd2);
        pidx = pidx + 6'd1;
        golden_fill(310, 278, 10, 10, 8'd2, 1);

        // 5c: BLIT_INDEXED 16x16 at (20, 30), mask=set
        push_cmd(pidx, 8'd2, 8'd1, 8'd0, 8'hFF, 16'd20, 16'd30, 16'd16, 16'd16, 32'h0003_2A00, 16'd16, 32'd256, 32'd3);
        pidx = pidx + 6'd1;
        for (row = 0; row < 16; row = row + 1) begin
            for (col = 0; col < 16; col = col + 1) begin
                tile_pix = 8'd32 + (((row * 16 + col) & 127));
                golden_pix[(30 + row) * 320 + (20 + col)]  = tile_pix;
                golden_mask[(30 + row) * 320 + (20 + col)] = 1'b1;
            end
        end

        // 5d: EXPAND_MONO 8x8 at (100, 260), color=3, mask=set (exercises 9-bit Y expansion past y=255)
        push_cmd(pidx, 8'd3, 8'd1, 8'd3, 8'hFF, 16'd100, 16'd260, 16'd8, 16'd8, 32'h0003_2C00, 16'd1, 32'd8, 32'd4);
        pidx = pidx + 6'd1;
        for (row = 0; row < 8; row = row + 1) begin
            case (row)
                0: glyph_row = 8'h55;
                1: glyph_row = 8'hAA;
                2: glyph_row = 8'hC3;
                3: glyph_row = 8'h3C;
                4: glyph_row = 8'hF0;
                5: glyph_row = 8'h0F;
                6: glyph_row = 8'h18;
                7: glyph_row = 8'h81;
                default: glyph_row = 8'h00;
            endcase
            for (col = 0; col < 8; col = col + 1) begin
                if (glyph_row[col]) begin
                    golden_pix[(260 + row) * 320 + (100 + col)]  = 8'd3;
                    golden_mask[(260 + row) * 320 + (100 + col)] = 1'b1;
                end
            end
        end

        // 5e: Intentionally invalid command (bad opcode=9) to prove error flagging + ring recovery
        push_cmd(pidx, 8'd9, 8'd0, 8'd0, 8'hFF, 16'd0, 16'd0, 16'd4, 16'd4, 32'd0, 16'd0, 32'd0, 32'd5);
        pidx = pidx + 6'd1;

        mmio_write(32'h7000_0018, {26'd0, pidx});
        mmio_write(32'h7000_0020, 32'd1);

        // Wait for draw engine to drain all 5 descriptors
        guard = 0;
        mmio_read(32'h7000_001C, rval);
        while (rval[5:0] !== pidx && guard < 200000) begin
            guard = guard + 1;
            mmio_read(32'h7000_001C, rval);
        end
        if (rval[5:0] !== pidx) $fatal(1, "Draw engine stalled at consumer=%0d != %0d", rval[5:0], pidx);

        // Check sticky ERR_OPCODE (0x01) was recorded cleanly, then clear
        mmio_read(32'h7000_000C, rval);
        if (rval[7:0] !== 8'h01) $fatal(1, "Expected ERR_OPCODE (0x01), got %h", rval);
        mmio_write(32'h7000_000C, 32'd1);

        // 6. Off-screen BLIT_READY read-back self-test on back buffer (Buffer 1 -> base 0x16800)
        // Pixel at (25, 32) came from BLIT_INDEXED row 2 col 5 -> 32 + 37 = 69
        mmio_write(32'h7000_0040, 32'h0001_6800 + (32 * 320 + 25));
        mmio_read(32'h7000_0048, rval);
        if (rval[7:0] !== golden_pix[32 * 320 + 25]) $fatal(1, "BLIT_READY mismatch at (25,32): got %0d exp %0d", rval[7:0], golden_pix[32 * 320 + 25]);
        // Clipped corner at (319, 287) -> color=2 (proves 9-bit Y scanout write path)
        mmio_write(32'h7000_0040, 32'h0001_6800 + (287 * 320 + 319));
        mmio_read(32'h7000_0048, rval);
        if (rval[7:0] !== 8'd2) $fatal(1, "Clipped corner mismatch at (319,287): got %0d exp 2", rval[7:0]);

        // 7. Request LIBRARY mode (1) + atomic presentation gen 1
        // First wait until active display (de == 1) so we prove swap NEVER happens mid-frame!
        wait (de === 1'b1);
        mmio_write(32'h7000_0034, 32'd1);
        mmio_write(32'h7000_0024, 32'd1);
        repeat (5) @(posedge clk_pico);
        mmio_read(32'h7000_0028, rval);
        if (rval !== 32'd0) $fatal(1, "VBLANK VIOLATION: completed_gen updated mid-frame to %0d", rval);

        // Wait for vblank swap completion
        guard = 0;
        mmio_read(32'h7000_0028, rval);
        while (rval !== 32'd1 && guard < 100000) begin
            guard = guard + 1;
            mmio_read(32'h7000_0028, rval);
        end
        if (rval !== 32'd1) $fatal(1, "Swap gen 1 did not complete at vblank!");
        mmio_read(32'h7000_002C, rval);
        if (rval[1:0] !== 2'b11) $fatal(1, "Expected front_buf=1 front_pal=1, got %b", rval[1:0]);
        mmio_read(32'h7000_004C, rval);
        if (rval === 32'd0) $fatal(1, "Expected frame_counter > 0");

        // 8. Scan out full 320x288 LIBRARY frame while simultaneously checking zero underflows & pixel-exact match!
        // Sync arm at start of active frame (wait for vbl == 0 right before de_rise on line 0)
        wait (vbl === 1'b1);
        @(negedge vbl);
        scan_px = 0;
        scan_py = 0;
        scan_de_prev = 1'b0;
        checked_pixels = 0;
        frames_checked = 0;
        verify_mode = 2'd1;
        verify_frame_en = 1'b1;

`ifdef ICARUS_4STATE
        // Verify 16 full active lines (5,120 pixels) + HBlank zeros under 4-state X-prop
        wait (scan_py == 16 && !de);
`else
        // Full 320x288 frame (92,160 pixels, including y=260..287) + full vblank/hblank zero-outside-DE check
        wait (frames_checked == 1);
`endif
        verify_frame_en = 1'b0;

        mmio_read(32'h7000_0030, rval);
        if (rval !== 32'd0) $fatal(1, "Scanout underflow occurred: count=%0d", rval);

        // 9. Switch to OVERLAY mode (2): draw partial mask in new back buffer (Buffer 0) & re-upload palette
        for (k = 0; k < 256; k = k + 1) begin
            mmio_write(32'h7000_2000 + (k * 4), {8'd0, golden_pal[k]});
        end
        // Full clear mask=clear (2) so guest shows through
        push_cmd(pidx, 8'd1, 8'd2, 8'd4, 8'hFF, 16'd0, 16'd0, 16'd320, 16'd240, 32'd0, 16'd0, 32'd0, 32'd6);
        pidx = pidx + 6'd1;
        golden_fill(0, 0, 320, 240, 8'd4, 2);
        // Overlay box at (0, 0, 32, 4), color=5, mask=set (1)
        push_cmd(pidx, 8'd1, 8'd1, 8'd5, 8'hFF, 16'd0, 16'd0, 16'd32, 16'd4, 32'd0, 16'd0, 32'd0, 32'd7);
        pidx = pidx + 6'd1;
        golden_fill(0, 0, 32, 4, 8'd5, 1);
        // Translucent 81.25% black scrim box at (32, 0, 32, 4), color=12, mask=set (1)
        push_cmd(pidx, 8'd1, 8'd1, 8'd12, 8'hFF, 16'd32, 16'd0, 16'd32, 16'd4, 32'd0, 16'd0, 32'd0, 32'd8);
        pidx = pidx + 6'd1;
        golden_fill(32, 0, 32, 4, 8'd12, 1);

        mmio_write(32'h7000_0018, {26'd0, pidx});
        guard = 0;
        mmio_read(32'h7000_001C, rval);
        while (rval[5:0] !== pidx && guard < 200000) begin
            guard = guard + 1;
            mmio_read(32'h7000_001C, rval);
        end
        if (rval[5:0] !== pidx) $fatal(1, "Overlay draw stalled");

        mmio_write(32'h7000_0034, 32'd2);
        mmio_write(32'h7000_0024, 32'd2);
        guard = 0;
        mmio_read(32'h7000_0028, rval);
        while (rval !== 32'd2 && guard < 200000) begin
            guard = guard + 1;
            mmio_read(32'h7000_0028, rval);
        end
        if (rval !== 32'd2) $fatal(1, "Overlay swap gen 2 failed");

        wait (vbl === 1'b1);
        @(negedge vbl);
        scan_px = 0;
        scan_py = 0;
        scan_de_prev = 1'b0;
        verify_mode = 2'd2;
        verify_frame_en = 1'b1;
        wait (scan_py == 6 && !de);
        verify_frame_en = 1'b0;

        mmio_read(32'h7000_0030, rval);
        if (rval !== 32'd0) $fatal(1, "Overlay scanout underflow: %0d", rval);

        // 10. Verify scale_2x == 1 pixel-doubling (640 px wide x 2 sub-rows per UI line, 0 underflows)
        begin : blk_scale_2x_chk
            integer sy, suby, sx;
            reg [23:0] exp2x;
            reg [23:0] pipe_exp [0:1];
            reg        pipe_de  [0:1];
            scale_2x   = 1'b1;
            use_2x_drv = 1'b1;
            de_2x      = 1'b0;
            vbl_2x     = 1'b1;
            ce_pix_2x  = 1'b0;
            guest_2x   = 24'd0;
            repeat (1200) @(posedge clk_56); // Allow line 0 prefetch during vbl (1080 cycles)
            vbl_2x     = 1'b0;
            repeat (40) @(posedge clk_56);

            for (sy = 0; sy < 3; sy = sy + 1) begin
                for (suby = 0; suby < 2; suby = suby + 1) begin
                    pipe_de[0]  = 1'b0; pipe_de[1]  = 1'b0;
                    pipe_exp[0] = 24'd0; pipe_exp[1] = 24'd0;
                    for (sx = 0; sx < 644; sx = sx + 1) begin
                        @(posedge clk_56);
                        if (sx < 640) begin
                            de_2x     <= 1'b1;
                            ce_pix_2x <= 1'b1;
                            guest_2x  <= {sx[7:0], sy[7:0], 8'h5A};
                            if (golden_mask[sy * 320 + (sx >> 1)]) begin
                                if (golden_pix[sy * 320 + (sx >> 1)] == 8'd12) begin
                                    exp2x = {
                                        {2'b00, sx[7:2]}  + {4'b0000, sx[7:4]},
                                        {2'b00, sy[7:2]}  + {4'b0000, sy[7:4]},
                                        {2'b00, 6'h16}    + {4'b0000, 4'h5}
                                    };
                                end else begin
                                    exp2x = golden_pal[golden_pix[sy * 320 + (sx >> 1)]];
                                end
                            end else begin
                                exp2x = {sx[7:0], sy[7:0], 8'h5A};
                            end
                        end else begin
                            de_2x     <= 1'b0;
                            ce_pix_2x <= 1'b0;
                            guest_2x  <= 24'd0;
                            exp2x     = 24'd0;
                        end
                        // Check comp_rgb 2x pixel aligned 2 28MHz cycles after de_2x/ce_pix_2x
                        @(posedge clk_56);
                        ce_pix_2x <= 1'b0;
                        if (pipe_de[1] && (comp_rgb !== pipe_exp[1])) begin
                            $fatal(1, "SCALE_2X MISMATCH at (sx=%0d, sy=%0d, suby=%0d): got=%h exp=%h",
                                   sx - 2, sy, suby, comp_rgb, pipe_exp[1]);
                        end
                        pipe_de[1]  = pipe_de[0];
                        pipe_exp[1] = pipe_exp[0];
                        pipe_de[0]  = (sx < 640);
                        pipe_exp[0] = exp2x;
                    end
                    // HBlank >= 600 clk_56 cycles (2x line period ~1880 clk_56 cycles)
                    repeat (600) @(posedge clk_56);
                end
            end
            use_2x_drv = 1'b0;
            scale_2x   = 1'b0;
        end

        mmio_read(32'h7000_0030, rval);
        if (rval !== 32'd0) $fatal(1, "Scale-2x scanout underflow: %0d", rval);

        $display("GFX_SIM PASS: mode=1/2+scale2x pixels=%0d underflows=0 front_buf_protected=1", checked_pixels);
        $finish;
    end
endmodule
