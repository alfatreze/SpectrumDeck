`timescale 1ns/1ps
// Dual-simulator (Verilator + Icarus 4-state) testbench for sd_savestate_engine:
//   1. Capture (00A0 Start) + APF bridge readback (KB-008 1-word-lag) + prefetch boundary crossing
//   2. Corrupt magic/version load rejection (savestate_load_err=1, RAM/regs untouched)
//   3. Full restore (00A4 Load) with +0x1000 padding tolerance (KB-016), CPU/paging/AY replay & RAM match
module tb_sd_savestate;
    reg clk_74a = 1'b0;
    reg clk_sys = 1'b0;
    always #6.75 clk_74a = ~clk_74a; // ~74.07 MHz
    always #4.46 clk_sys = ~clk_sys; // ~112.1 MHz

    reg         pll_locked_74a = 1'b0;
    reg         reset_sys      = 1'b1;

    wire        savestate_supported;
    wire [31:0] savestate_addr, savestate_size, savestate_maxloadsize;
    reg         savestate_start = 1'b0;
    wire        savestate_start_ack, savestate_start_busy, savestate_start_ok, savestate_start_err;
    reg         savestate_load  = 1'b0;
    wire        savestate_load_ack, savestate_load_busy, savestate_load_ok, savestate_load_err;

    reg         bridge_wr      = 1'b0;
    reg         bridge_rd      = 1'b0;
    reg [31:0]  bridge_addr    = 32'd0;
    reg [31:0]  bridge_wr_data = 32'd0;
    wire [31:0] bridge_rd_data;
    reg         ext_capture_req = 1'b0;
    reg         ext_restore_req = 1'b0;
    wire        ext_busy, ext_ok, ext_err;

    reg [211:0] cpu_reg        = 212'd0;
    reg [7:0]   page_reg       = 8'd0;
    reg [7:0]   page_reg_plus3 = 8'd0;
    reg [7:0]   page_reg_p1024 = 8'd0;
    reg [2:0]   page_128k      = 3'd0;
    reg [2:0]   border_color   = 3'd0;
    reg         page_scr_copy  = 1'b0;
    reg         shadow_rom     = 1'b0;
    reg         ear_out        = 1'b0;
    reg         mic_out        = 1'b0;
    reg [4:0]   status_arch    = 5'd0;

    reg         psg_we         = 1'b0;
    reg         psg_bc         = 1'b0;
    reg [7:0]   cpu_dout       = 8'd0;

    wire [211:0] ss_reg;
    wire         ss_reg_set;
    wire [7:0]   ss_7ffd, ss_1ffd, ss_eff7;
    wire [2:0]   ss_p128k, ss_border;
    wire         ss_scr_copy, ss_shadow_rom, ss_ear_out, ss_mic_out;
    wire [4:0]   ss_hw;
    wire         ss_hwset;
    wire         ss_ay_active, ss_ay_wr, ss_ay_bc;
    wire [7:0]   ss_ay_data;

    wire         ss_pause_req;
    reg          pause_z80     = 1'b0;
    wire         ss_bus_active;
    wire [24:0]  ss_ram_addr;
    wire [7:0]   ss_ram_din;
    wire         ss_ram_rd, ss_ram_we;
    reg [7:0]    ram_dout      = 8'd0;
    reg          ram_ready     = 1'b1;

    always @(posedge clk_sys) begin
        if (reset_sys) pause_z80 <= 1'b0;
        else           pause_z80 <= ss_pause_req;
    end

    sd_savestate_engine dut (
        .clk_74a              (clk_74a),
        .pll_locked_74a       (pll_locked_74a),
        .clk_sys              (clk_sys),
        .reset_sys            (reset_sys),
        .savestate_supported  (savestate_supported),
        .savestate_addr       (savestate_addr),
        .savestate_size       (savestate_size),
        .savestate_maxloadsize(savestate_maxloadsize),
        .savestate_start      (savestate_start),
        .savestate_start_ack  (savestate_start_ack),
        .savestate_start_busy (savestate_start_busy),
        .savestate_start_ok   (savestate_start_ok),
        .savestate_start_err  (savestate_start_err),
        .savestate_load       (savestate_load),
        .savestate_load_ack   (savestate_load_ack),
        .savestate_load_busy  (savestate_load_busy),
        .savestate_load_ok    (savestate_load_ok),
        .savestate_load_err   (savestate_load_err),
        .bridge_wr            (bridge_wr),
        .bridge_rd            (bridge_rd),
        .bridge_addr          (bridge_addr),
        .bridge_wr_data       (bridge_wr_data),
        .bridge_rd_data       (bridge_rd_data),
        .ext_capture_req      (ext_capture_req),
        .ext_restore_req      (ext_restore_req),
        .ext_busy             (ext_busy),
        .ext_ok               (ext_ok),
        .ext_err              (ext_err),
        .cpu_reg              (cpu_reg),
        .page_reg             (page_reg),
        .page_reg_plus3       (page_reg_plus3),
        .page_reg_p1024       (page_reg_p1024),
        .page_128k            (page_128k),
        .border_color         (border_color),
        .page_scr_copy        (page_scr_copy),
        .shadow_rom           (shadow_rom),
        .ear_out              (ear_out),
        .mic_out              (mic_out),
        .status_arch          (status_arch),
        .psg_we               (psg_we),
        .psg_bc               (psg_bc),
        .cpu_dout             (cpu_dout),
        .ss_reg               (ss_reg),
        .ss_reg_set           (ss_reg_set),
        .ss_7ffd              (ss_7ffd),
        .ss_1ffd              (ss_1ffd),
        .ss_eff7              (ss_eff7),
        .ss_p128k             (ss_p128k),
        .ss_border            (ss_border),
        .ss_scr_copy          (ss_scr_copy),
        .ss_shadow_rom        (ss_shadow_rom),
        .ss_ear_out           (ss_ear_out),
        .ss_mic_out           (ss_mic_out),
        .ss_hw                (ss_hw),
        .ss_hwset             (ss_hwset),
        .ss_ay_active         (ss_ay_active),
        .ss_ay_wr             (ss_ay_wr),
        .ss_ay_bc             (ss_ay_bc),
        .ss_ay_data           (ss_ay_data),
        .ss_pause_req         (ss_pause_req),
        .pause_z80            (pause_z80),
        .rom_load             (1'b0),
        .snap_reset           (1'b0),
        .tape_req             (1'b0),
        .ss_bus_active        (ss_bus_active),
        .ss_ram_addr          (ss_ram_addr),
        .ss_ram_din           (ss_ram_din),
        .ss_ram_rd            (ss_ram_rd),
        .ss_ram_we            (ss_ram_we),
        .ram_dout             (ram_dout),
        .ram_ready            (ram_ready)
    );

    // Mock 4 MiB SDRAM covering guest [0..0x1FFFF] + staging [0x200000..0x2200FF]
    reg [7:0] guest_ram [0:131071];
    reg [7:0] stage_ram [0:131327];
    reg       sd_busy = 1'b0;
    reg [1:0] sd_cnt  = 2'd0;
    reg       sd_we_r = 1'b0;
    reg [24:0] sd_addr_r = 25'd0;
    reg [7:0]  sd_din_r  = 8'd0;

    always @(posedge clk_sys) begin
        if (reset_sys) begin
            sd_busy   <= 1'b0;
            ram_ready <= 1'b1;
            ram_dout  <= 8'd0;
        end else if (sd_busy) begin
            if (sd_cnt != 2'd0) begin
                sd_cnt <= sd_cnt - 2'd1;
            end else begin
                if (sd_we_r) begin
                    if (sd_addr_r < 25'h020000) begin
                        guest_ram[sd_addr_r[16:0]] <= sd_din_r;
                    end else if (sd_addr_r >= 25'h200000 && sd_addr_r < 25'h220100) begin
                        stage_ram[sd_addr_r[17:0]] <= sd_din_r;
                    end
                end else begin
                    if (sd_addr_r < 25'h020000) begin
                        ram_dout <= guest_ram[sd_addr_r[16:0]];
                    end else if (sd_addr_r >= 25'h200000 && sd_addr_r < 25'h220100) begin
                        ram_dout <= stage_ram[sd_addr_r[17:0]];
                    end else begin
                        ram_dout <= 8'hFF;
                    end
                end
                ram_ready <= 1'b1;
                sd_busy   <= 1'b0;
            end
        end else if (ss_bus_active && (ss_ram_rd || ss_ram_we)) begin
            ram_ready <= 1'b0;
            sd_busy   <= 1'b1;
            sd_cnt    <= 2'd1;
            sd_we_r   <= ss_ram_we;
            sd_addr_r <= ss_ram_addr;
            sd_din_r  <= ss_ram_din;
        end
    end

    // Monitor restored shadow events
    reg         saw_reg_set = 1'b0;
    reg [211:0] cap_restored_reg = 212'd0;
    reg [7:0]   cap_7ffd = 8'd0, cap_1ffd = 8'd0;
    reg [2:0]   cap_border = 3'd0;
    reg         saw_hwset = 1'b0;
    reg [4:0]   cap_hw = 5'd0;
    integer     ay_wr_count = 0;
    reg [7:0]   ay_last_data = 8'd0;
    reg         prev_ay_wr = 1'b0;

    always @(posedge clk_sys) begin
        if (ss_reg_set) begin
            saw_reg_set      <= 1'b1;
            cap_restored_reg <= ss_reg;
            cap_7ffd         <= ss_7ffd;
            cap_1ffd         <= ss_1ffd;
            cap_border       <= ss_border;
        end
        if (ss_hwset) begin
            saw_hwset <= 1'b1;
            cap_hw    <= ss_hw;
        end
        prev_ay_wr <= ss_ay_active && ss_ay_wr;
        if ((ss_ay_active && ss_ay_wr) && !prev_ay_wr) begin
            ay_wr_count  <= ay_wr_count + 1;
            ay_last_data <= ss_ay_data;
        end
    end

    task automatic write_psg(input bc_val, input [7:0] val);
        begin
            @(negedge clk_sys);
            psg_bc   = bc_val;
            cpu_dout = val;
            psg_we   = 1'b1;
            repeat (3) @(posedge clk_sys);
            @(negedge clk_sys);
            psg_we   = 1'b0;
            repeat (3) @(posedge clk_sys);
        end
    endtask

    task automatic apf_bridge_write(input [31:0] addr, input [31:0] data, input integer gap_cycles);
        integer g;
        begin
            @(negedge clk_74a);
            bridge_addr    = addr;
            bridge_wr_data = data;
            bridge_wr      = 1'b1;
            bridge_rd      = 1'b0;
            @(posedge clk_74a);
            @(negedge clk_74a);
            bridge_wr      = 1'b0;
            for (g = 0; g < gap_cycles; g = g + 1) @(posedge clk_74a);
        end
    endtask

    task automatic apf_bridge_read_lag(input [31:0] addr, input integer gap_cycles, output [31:0] prev_word);
        integer g;
        begin
            @(negedge clk_74a);
            bridge_addr = addr;
            bridge_wr   = 1'b0;
            bridge_rd   = 1'b1;
            prev_word   = bridge_rd_data;
            @(posedge clk_74a);
            @(negedge clk_74a);
            bridge_rd   = 1'b0;
            for (g = 0; g < gap_cycles; g = g + 1) @(posedge clk_74a);
        end
    endtask

    reg [31:0] saved_words [0:25];
    reg [31:0] w_out, dummy;
    integer    i, cyc;

    initial begin
        for (i = 0; i < 131072; i = i + 1) begin
            guest_ram[i] = (i[7:0] ^ i[15:8] ^ (i[16] ? 8'h5A : 8'hA5));
        end
        for (i = 0; i < 131328; i = i + 1) begin
            stage_ram[i] = 8'd0;
        end

        repeat (10) @(posedge clk_74a);
        pll_locked_74a = 1'b1;
        repeat (12) @(posedge clk_sys);
        reset_sys = 1'b0;
        repeat (10) @(posedge clk_sys);

        if (savestate_supported !== 1'b1 || savestate_addr !== 32'h4000_0000 ||
            savestate_size !== 32'h0002_0100 || savestate_maxloadsize !== 32'h0002_1100) begin
            $display("FAIL: unexpected APF constants");
            $fatal(1);
        end

        // Configure synthetic guest state + dual AY snoop writes
        cpu_reg        = {4'hB, 16'hCAFE, 192'h12345678_9ABCDEF0_00112233_44556677_8899AABB_CCDDEEFF};
        page_reg       = 8'h1D;
        page_reg_plus3 = 8'h05;
        page_reg_p1024 = 8'h03;
        page_128k      = 3'd2;
        border_color   = 3'd6;
        page_scr_copy  = 1'b1;
        shadow_rom     = 1'b1;
        ear_out        = 1'b1;
        mic_out        = 1'b0;
        status_arch    = 5'd4; // ARCH_ZX3

        write_psg(1'b1, 8'hFE); // select chip 1
        write_psg(1'b1, 8'h07);
        write_psg(1'b0, 8'h38); // AY1 R7 = 0x38
        write_psg(1'b1, 8'hFF); // select chip 0
        write_psg(1'b1, 8'h08);
        write_psg(1'b0, 8'h0F); // AY0 R8 = 0x0F

        // 1. Trigger 00A0 Start (Capture)
        @(negedge clk_74a);
        savestate_start = 1'b1;
        cyc = 0;
        while (!savestate_start_ack && cyc < 50) begin
            @(posedge clk_74a);
            cyc = cyc + 1;
        end
        if (!savestate_start_ack) begin
            $display("FAIL: savestate_start_ack timeout");
            $fatal(1);
        end
        @(negedge clk_74a);
        savestate_start = 1'b0;

        cyc = 0;
        while (savestate_start_busy && cyc < 2000000) begin
            @(posedge clk_74a);
            cyc = cyc + 1;
        end
        if (!savestate_start_ok || savestate_start_err || pause_z80) begin
            $display("FAIL: capture failed ok=%b err=%b pause=%b", savestate_start_ok, savestate_start_err, pause_z80);
            $fatal(1);
        end

        // Readback header words 0..19 via APF 1-word-lag bridge_rd (words 0 & 1 are pre-cached!)
        apf_bridge_read_lag(32'h4000_0000, 4, dummy);
        for (i = 0; i < 20; i = i + 1) begin
            apf_bridge_read_lag(32'h4000_0000 + ((i + 1) * 4), 4, saved_words[i]);
        end
        if (saved_words[0] !== 32'h53445353 || saved_words[1] !== 32'h01000000) begin
            $display("FAIL: captured header magic/ver mismatch %h %h", saved_words[0], saved_words[1]);
            $fatal(1);
        end
        if (saved_words[9] !== 32'h1D050302 || saved_words[10][31:24] !== 8'h06) begin
            $display("FAIL: captured paging/border mismatch %h %h", saved_words[9], saved_words[10]);
            $fatal(1);
        end

        // Stream sequential words crossing block boundary (words 0..140, crossing word 128 prefetch!)
        apf_bridge_read_lag(32'h4000_0000 + (64 * 4), 4, dummy);
        for (i = 64; i < 140; i = i + 1) begin
            apf_bridge_read_lag(32'h4000_0000 + ((i + 1) * 4), 25, w_out);
            // Word 64 is RAM bytes 0..3 -> ((0^0^A5)=A5, (1^0^A5)=A4, ...)
            if (i == 64 && w_out !== 32'hA5A4A7A6) begin
                $display("FAIL: word 64 RAM[0..3] mismatch got %h expected A5A4A7A6", w_out);
                $fatal(1);
            end
            if (i == 130 && w_out[31:24] !== (8'd8 ^ 8'd1 ^ 8'hA5)) begin
                $display("FAIL: word 130 (across block 1->2 prefetch) mismatch got %h", w_out);
                $fatal(1);
            end
        end

        // 2. Corrupt header magic over bridge_wr -> verify 00A4 Load fails cleanly
        apf_bridge_write(32'h4000_0000, 32'h42414421, 10);
        // Wait for wr_fifo drain
        repeat (80) @(posedge clk_74a);

        // Mutate guest RAM to prove corrupt load does NOT touch guest RAM
        guest_ram[0] = 8'hEE;
        saw_reg_set = 1'b0;
        @(negedge clk_74a);
        savestate_load = 1'b1;
        while (!savestate_load_ack) @(posedge clk_74a);
        @(negedge clk_74a);
        savestate_load = 1'b0;
        cyc = 0;
        while (savestate_load_busy && cyc < 100000) begin
            @(posedge clk_74a);
            cyc = cyc + 1;
        end
        if (!savestate_load_err || savestate_load_ok || saw_reg_set || guest_ram[0] !== 8'hEE) begin
            $display("FAIL: corrupt load check err=%b ok=%b reg_set=%b ram0=%h",
                     savestate_load_err, savestate_load_ok, saw_reg_set, guest_ram[0]);
            $fatal(1);
        end

        // 3. Repair header + write trailing KB-016 padding (>0x20100) + run full Restore
        apf_bridge_write(32'h4000_0000, 32'h53445353, 8);
        apf_bridge_write(32'h4002_0100, 32'hDEAD_BEEF, 8); // +padding ignored safely
        apf_bridge_write(32'h4002_0400, 32'h1234_5678, 8);
        repeat (80) @(posedge clk_74a);

        // Zero guest regs & mutate guest RAM + change arch to test ss_hwset & RAM restore
        status_arch = 5'd0;
        for (i = 0; i < 131072; i = i + 1) guest_ram[i] = 8'h00;
        saw_reg_set = 1'b0;
        saw_hwset   = 1'b0;
        ay_wr_count = 0;

        @(negedge clk_74a);
        savestate_load = 1'b1;
        while (!savestate_load_ack) @(posedge clk_74a);
        @(negedge clk_74a);
        savestate_load = 1'b0;

        cyc = 0;
        while (savestate_load_busy && cyc < 2000000) begin
            @(posedge clk_74a);
            cyc = cyc + 1;
        end
        if (!savestate_load_ok || savestate_load_err || !saw_reg_set || !saw_hwset || pause_z80) begin
            $display("FAIL: restore failed ok=%b err=%b reg=%b hw=%b pause=%b",
                     savestate_load_ok, savestate_load_err, saw_reg_set, saw_hwset, pause_z80);
            $fatal(1);
        end
        if (cap_restored_reg !== cpu_reg || cap_7ffd !== 8'h1D || cap_1ffd !== 8'h05 ||
            cap_border !== 3'd6 || cap_hw !== 5'd4) begin
            $display("FAIL: restored reg/paging/border/hw mismatch %h %h %h %d %d",
                     cap_restored_reg, cap_7ffd, cap_1ffd, cap_border, cap_hw);
            $fatal(1);
        end
        if (ay_wr_count !== 69 || ay_last_data !== 8'hFF) begin
            $display("FAIL: expected 69 AY replay writes ending with 0xFF, got %0d last=%h",
                     ay_wr_count, ay_last_data);
            $fatal(1);
        end
        for (i = 0; i < 131072; i = i + 1) begin
            if (guest_ram[i] !== (i[7:0] ^ i[15:8] ^ (i[16] ? 8'h5A : 8'hA5))) begin
                $display("FAIL: restored RAM mismatch at %0d: got %h", i, guest_ram[i]);
                $fatal(1);
            end
        end

        // 4. Phase 2B: ext_capture_req / ext_restore_req (sticky ext_ok / ext_err)
        @(negedge clk_sys);
        ext_capture_req = 1'b1;
        repeat (8) @(posedge clk_sys); // >= 1 clk_pico hold
        @(negedge clk_sys);
        ext_capture_req = 1'b0;
        cyc = 0;
        while (ext_busy && cyc < 2000000) begin
            @(posedge clk_sys);
            cyc = cyc + 1;
        end
        if (!ext_ok || ext_err) begin
            $display("FAIL: ext_capture failed ok=%b err=%b", ext_ok, ext_err);
            $fatal(1);
        end
        // Verify ext_ok stays sticky for slow clk_pico readers
        repeat (20) @(posedge clk_sys);
        if (!ext_ok) begin
            $display("FAIL: ext_ok did not stay sticky across clk_pico cycles");
            $fatal(1);
        end

        // Wipe guest RAM & restore via ext_restore_req
        for (i = 0; i < 131072; i = i + 1) guest_ram[i] = 8'h55;
        ay_wr_count = 0;
        @(negedge clk_sys);
        ext_restore_req = 1'b1;
        repeat (8) @(posedge clk_sys);
        @(negedge clk_sys);
        ext_restore_req = 1'b0;
        cyc = 0;
        while (ext_busy && cyc < 2000000) begin
            @(posedge clk_sys);
            cyc = cyc + 1;
        end
        if (!ext_ok || ext_err || ay_wr_count !== 69 || guest_ram[0] !== 8'hA5) begin
            $display("FAIL: ext_restore failed ok=%b err=%b ay=%0d ram0=%h",
                     ext_ok, ext_err, ay_wr_count, guest_ram[0]);
            $fatal(1);
        end

        $display("SAVESTATE_SIM PASS: cap_hdr=1 prefetch_cross=1 corrupt_reject=1 rst_ram=131072 ay_replay=69 ext_op=1");
        $finish;
    end
endmodule
