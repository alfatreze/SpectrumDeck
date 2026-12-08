`timescale 1ns/1ps
// Clean-room spec harness for M3 Tier 2 upstream MiSTer accuracy backports (ADR-009):
// 1. snap_loader: 48K .sna, 128K .sna (top_bank=3 bank-copy + 5 banks; top_bank=5 6 banks), .z80 AY restore
// 2. ym2149 & turbosound: Port B IOB_in read, LFSR bit0^bit3, R13 env_reset phase, monotonic volume, unclipped dual PSG sum
// 3. smart_tape: custom-loader .tap auto-resume (>=32 tight #FE reads), 8-read KEY-SCAN immunity, manual pause immunity
// 4. wd1793: reset sector==1, Type I error clear, SEEK wdreg_track update, STEP 0/255 clamp, READ ADDRESS sector<=track
module tb_m3_tier2_accuracy;
    localparam [4:0] ARCH_ZX48  = 5'b01100;
    localparam [4:0] ARCH_ZX128 = 5'b00000; // Wait: must be non-zero in snap_loader check! Use real core_top non-zero encodings:
    localparam [4:0] A_ZX48  = 5'd12;
    localparam [4:0] A_ZX128 = 5'd1;
    localparam [4:0] A_ZX3   = 5'd16;
    localparam [4:0] A_P128  = 5'd2;

    reg clk_sys = 1'b0;
    always #4.5 clk_sys = ~clk_sys;

    reg clk_aud = 1'b0;
    always #9.0 clk_aud = ~clk_aud;

    reg clk_74a = 1'b0;
    always #6.7 clk_74a = ~clk_74a;

    // -------------------------------------------------------------------------
    // 5. filenameram KB-008 1-word-lag bridge read + 0x0192 core_bridge_cmd DUT
    // -------------------------------------------------------------------------
    wire        of_reset_n;
    reg  [31:0] of_bridge_addr = 32'd0;
    reg         of_bridge_rd = 1'b0;
    reg         of_bridge_wr = 1'b0;
    reg  [31:0] of_bridge_wr_data = 32'd0;
    wire [31:0] of_cmd_rd_data;
    reg   [6:0] of_fn_rd_addr = 7'd0;
    wire [31:0] of_fn_a_dout;
    reg         of_fn_wr = 1'b0;
    reg   [6:0] of_fn_addr = 7'd0;
    reg  [31:0] of_fn_din = 32'd0;
    reg         of_wstrb = 1'b0;
    reg         of_openfile_req = 1'b0;
    reg  [15:0] of_slot_id = 16'd0;
    reg  [31:0] of_param_ptr = 32'd0;
    wire        of_ack, of_done;
    wire  [2:0] of_err;
    wire        of_idle;

    always @(posedge clk_74a) begin
        if (of_bridge_rd && of_bridge_addr[31:28] == 4'h7)
            of_fn_rd_addr <= of_bridge_addr[8:2];
    end

    bram_block_dp #(.DATA(32), .ADDR(7)) u_filenameram (
        .a_clk (clk_74a),
        .a_wr  (of_bridge_wr && of_bridge_addr[31:28] == 4'h7),
        .a_addr(of_bridge_wr ? of_bridge_addr[8:2] : of_fn_rd_addr),
        .a_din ({of_bridge_wr_data[7:0], of_bridge_wr_data[15:8], of_bridge_wr_data[23:16], of_bridge_wr_data[31:24]}),
        .a_dout(of_fn_a_dout),
        .b_clk (clk_sys),
        .b_wr  (of_fn_wr),
        .b_addr(of_fn_addr),
        .b_din (of_fn_din),
        .b_dout()
    );

    wire [31:0] of_bridge_rd_mux =
        (of_bridge_addr[31:28] == 4'h7) ? {of_fn_a_dout[7:0], of_fn_a_dout[15:8], of_fn_a_dout[23:16], of_fn_a_dout[31:24]} :
        (of_bridge_addr[31:24] == 8'hF8) ? of_cmd_rd_data : 32'd0;

    core_bridge_cmd #(.DIRECT_BRIDGE_CMD(1)) u_of_bridge (
        .clk(clk_74a),
        .reset_n(of_reset_n),
        .bridge_endian_little(1'b0),
        .bridge_addr(of_bridge_addr),
        .bridge_rd(of_bridge_rd),
        .bridge_rd_data(of_cmd_rd_data),
        .bridge_wr(of_bridge_wr),
        .bridge_wr_data(of_bridge_wr_data),
        .status_boot_done(1'b1),
        .status_setup_done(1'b0),
        .status_running(1'b1),
        .dataslot_requestread(), .dataslot_requestread_id(),
        .dataslot_requestread_ack(1'b1), .dataslot_requestread_ok(1'b1),
        .dataslot_requestwrite(), .dataslot_requestwrite_id(), .dataslot_requestwrite_size(),
        .dataslot_requestwrite_ack(1'b1), .dataslot_requestwrite_ok(1'b1),
        .dataslot_update(), .dataslot_update_id(), .dataslot_update_size(),
        .dataslot_update_s(), .dataslot_update_id_s(), .dataslot_update_size_s(),
        .dataslot_allcomplete(),
        .rtc_epoch_seconds(), .rtc_date_bcd(), .rtc_time_bcd(), .rtc_valid(),
        .savestate_supported(1'b0), .savestate_addr(32'd0), .savestate_size(32'd0), .savestate_maxloadsize(32'd0),
        .osnotify_inmenu(),
        .osnotify_docked(),
        .savestate_start(), .savestate_start_ack(1'b0), .savestate_start_busy(1'b0), .savestate_start_ok(1'b0), .savestate_start_err(1'b0),
        .savestate_load(), .savestate_load_ack(1'b0), .savestate_load_busy(1'b0), .savestate_load_ok(1'b0), .savestate_load_err(1'b0),
        .target_dataslot_read_s(1'b0), .target_dataslot_read_48_s(1'b0),
        .target_dataslot_write_s(1'b0), .target_dataslot_write_48_s(1'b0),
        .target_dataslot_getfile_s(1'b0),
        .target_dataslot_openfile_s(of_openfile_req),
        .target_dataslot_ack(), .target_dataslot_ack_s(),
        .target_dataslot_done(of_done), .target_dataslot_done_s(),
        .target_dataslot_err(of_err), .target_dataslot_err_s(),
        .target_dataslot_id_s(of_slot_id),
        .target_dataslot_slotoffset_s(32'd0),
        .target_dataslot_slotoffset_48_s(16'd0),
        .target_dataslot_bridgeaddr_s(32'd0),
        .target_dataslot_length_s(32'd0),
        .target_buffer_param_struct(of_param_ptr),
        .target_buffer_resp_struct(32'd0),
        .datatable_addr(10'd0), .datatable_wren(1'b0), .datatable_data(32'd0), .datatable_q(),
        .i_clk_sync(clk_74a),
        .supervisor_reset_n(1'b1),
        .i_write_strobe(of_wstrb),
        .i_request_flag(1'b0),
        .o_ack_flag(of_ack),
        .bridge_reset_n_out(),
        .actual_accept_out(), .actual_packet_out(),
        .target_idle_out(of_idle),
        .terminal_receipt_out(), .update_event_out(), .update_id_out(), .update_size_out()
    );

    task of_bridge_read_1beat(input [31:0] addr, output [31:0] captured_prev);
        begin
            @(negedge clk_74a);
            of_bridge_addr <= addr;
            repeat (3) @(negedge clk_74a);
            captured_prev = of_bridge_rd_mux;
            of_bridge_rd <= 1'b1;
            @(negedge clk_74a);
            of_bridge_rd <= 1'b0;
            repeat (2) @(negedge clk_74a);
        end
    endtask

    // -------------------------------------------------------------------------
    // 1. snap_loader DUT + Behavioral SDRAM (8 x 16 KiB banks)
    // -------------------------------------------------------------------------
    reg         sl_cpu_rst_ready = 1'b0;
    reg         sl_dl = 1'b0;
    reg  [24:0] sl_iaddr = 25'd0;
    reg   [7:0] sl_idata = 8'd0;
    reg         sl_iwr = 1'b0;
    wire        sl_iwait;
    reg         sl_sna = 1'b0;
    reg         sl_ram_ready = 1'b1;
    reg   [7:0] sl_ram_din = 8'd0;
    wire        sl_ram_rd;
    wire [211:0] sl_reg;
    wire        sl_reg_set;
    wire [24:0] sl_addr;
    wire  [7:0] sl_dout;
    wire        sl_wr;
    wire        sl_reset;
    wire        sl_hwset;
    wire  [4:0] sl_hw;
    reg   [4:0] sl_hw_ack = 5'd0;
    wire  [2:0] sl_border;
    wire  [7:0] sl_1ffd;
    wire  [7:0] sl_7ffd;
    wire        sl_ay_active;
    wire        sl_ay_wr;
    wire        sl_ay_bc;
    wire  [7:0] sl_ay_data;

    snap_loader #(A_ZX48, A_ZX128, A_ZX3, A_P128) u_snap (
        .clk_sys(clk_sys),
        .cpu_reset_ready(sl_cpu_rst_ready),
        .ioctl_download(sl_dl),
        .ioctl_addr(sl_iaddr),
        .ioctl_data(sl_idata),
        .ioctl_wr(sl_iwr),
        .ioctl_wait(sl_iwait),
        .snap_sna(sl_sna),
        .ram_ready(sl_ram_ready),
        .ram_din(sl_ram_din),
        .rd(sl_ram_rd),
        .REG(sl_reg),
        .REGSet(sl_reg_set),
        .addr(sl_addr),
        .dout(sl_dout),
        .wr(sl_wr),
        .reset(sl_reset),
        .hwset(sl_hwset),
        .hw(sl_hw),
        .hw_ack(sl_hw_ack),
        .border(sl_border),
        .reg_1ffd(sl_1ffd),
        .reg_7ffd(sl_7ffd),
        .ay_active(sl_ay_active),
        .ay_wr(sl_ay_wr),
        .ay_bc(sl_ay_bc),
        .ay_data(sl_ay_data)
    );

    reg [7:0] ram_mem[0:131071]; // 8 banks * 16384 bytes
    reg [1:0] ram_delay = 2'd0;
    always @(posedge clk_sys) begin
        if (sl_wr && !ram_delay) begin
            ram_mem[sl_addr[16:0]] <= sl_dout;
            sl_ram_ready <= 1'b0;
            ram_delay <= 2'd2;
        end else if (sl_ram_rd && !ram_delay) begin
            sl_ram_din <= ram_mem[sl_addr[16:0]];
            sl_ram_ready <= 1'b0;
            ram_delay <= 2'd2;
        end else if (ram_delay != 2'd0) begin
            ram_delay <= ram_delay - 2'd1;
            if (ram_delay == 2'd1) sl_ram_ready <= 1'b1;
        end
    end

    task snap_send_byte(input [24:0] baddr, input [7:0] bval);
        integer guard;
        begin
            guard = 0;
            while ((sl_iwait || !sl_ram_ready) && guard < 500000) begin
                @(posedge clk_sys); #1;
                guard = guard + 1;
            end
            if (sl_iwait || !sl_ram_ready) begin
                $display("M3_TIER2 FAIL: sl_iwait/ram_ready timeout at addr=%0d", baddr);
                $fatal(1);
            end
            sl_iaddr <= baddr;
            sl_idata <= bval;
            sl_iwr <= 1'b1;
            @(posedge clk_sys);
            sl_iwr <= 1'b0;
            @(posedge clk_sys); #1;
            guard = 0;
            while ((sl_iwait || !sl_ram_ready) && guard < 500000) begin
                @(posedge clk_sys); #1;
                guard = guard + 1;
            end
            if (sl_iwait || !sl_ram_ready) begin
                $display("M3_TIER2 FAIL: post-byte sl_iwait timeout at addr=%0d", baddr);
                $fatal(1);
            end
        end
    endtask

    task snap_finish;
        integer guard;
        begin
            guard = 0;
            while (sl_iwait && guard < 200000) begin
                @(posedge clk_sys);
                guard = guard + 1;
            end
            if (sl_iwait) begin
                $display("M3_TIER2 FAIL: sl_iwait timeout before finish");
                $fatal(1);
            end
            sl_dl <= 1'b0;
            @(posedge clk_sys);
            @(posedge clk_sys);
            if (!sl_hwset) begin
                $display("M3_TIER2 FAIL: expected sl_hwset after snapshot download");
                $fatal(1);
            end
            sl_hw_ack <= sl_hw;
            @(posedge clk_sys);
            @(posedge clk_sys);
        end
    endtask

    // -------------------------------------------------------------------------
    // 2. YM2149 + Turbosound DUTs
    // -------------------------------------------------------------------------
    reg        ym_ce = 1'b0;
    reg        ym_rst = 1'b1;
    reg        ym_bdir = 1'b0;
    reg        ym_bc = 1'b0;
    reg  [7:0] ym_di = 8'd0;
    wire [7:0] ym_do;
    wire [7:0] ym_a, ym_b, ym_c;
    reg  [7:0] ym_ioa_in = 8'hAA;
    reg  [7:0] ym_iob_in = 8'h55;

    YM2149 u_ym (
        .CLK(clk_aud),
        .CE(ym_ce),
        .RESET(ym_rst),
        .BDIR(ym_bdir),
        .BC(ym_bc),
        .DI(ym_di),
        .DO(ym_do),
        .CHANNEL_A(ym_a),
        .CHANNEL_B(ym_b),
        .CHANNEL_C(ym_c),
        .SEL(1'b0),
        .MODE(1'b0),
        .ACTIVE(),
        .IOA_in(ym_ioa_in),
        .IOA_out(),
        .IOB_in(ym_iob_in),
        .IOB_out()
    );

    reg        ts_rst = 1'b1;
    reg        ts_ce = 1'b1;
    reg        ts_bdir = 1'b0;
    reg        ts_bc = 1'b0;
    reg  [7:0] ts_di = 8'd0;
    wire [7:0] ts_do;
    wire [11:0] ts_l, ts_r;

    turbosound u_ts (
        .RESET(ts_rst),
        .CLK(clk_aud),
        .CE(ts_ce),
        .ENABLE(1'b1),
        .PSG_MIX(1'b0),
        .PSG_TYPE(1'b0),
        .BDIR(ts_bdir),
        .BC(ts_bc),
        .DI(ts_di),
        .DO(ts_do),
        .CHANNEL_L(ts_l),
        .CHANNEL_R(ts_r)
    );

    task ym_write_reg(input [7:0] r, input [7:0] v);
        begin
            ym_bdir <= 1'b1; ym_bc <= 1'b1; ym_di <= r; @(posedge clk_aud);
            ym_bdir <= 1'b1; ym_bc <= 1'b0; ym_di <= v; @(posedge clk_aud);
            ym_bdir <= 1'b0; ym_bc <= 1'b0; @(posedge clk_aud);
        end
    endtask

    task ym_read_reg(input [7:0] r, output [7:0] v);
        begin
            ym_bdir <= 1'b1; ym_bc <= 1'b1; ym_di <= r; @(posedge clk_aud);
            ym_bdir <= 1'b0; ym_bc <= 1'b1; @(posedge clk_aud);
            #1; v = ym_do;
            ym_bdir <= 1'b0; ym_bc <= 1'b0; @(posedge clk_aud);
        end
    endtask

    task ts_write(input reg is_addr, input [7:0] val);
        begin
            ts_bc <= is_addr;
            ts_di <= val;
            ts_bdir <= 1'b1;
            repeat (6) @(posedge clk_aud);
            ts_bdir <= 1'b0;
            repeat (6) @(posedge clk_aud);
        end
    endtask

    // -------------------------------------------------------------------------
    // 3. smart_tape DUT
    // -------------------------------------------------------------------------
    reg        tp_rst = 1'b1;
    reg        tp_ce = 1'b0;
    reg        tp_pause = 1'b0;
    reg        tp_prev = 1'b0;
    reg        tp_next = 1'b0;
    wire       tp_turbo;
    wire       tp_led, tp_active, tp_avail;
    wire       tp_rd;
    wire [24:0] tp_addr;
    reg  [7:0] tp_din = 8'd0;
    reg        tp_dl = 1'b0;
    reg  [1:0] tp_mode = 2'd0;
    reg [24:0] tp_size = 25'd0;
    reg        tp_req_hdr = 1'b0;
    wire       tp_aout;
    reg [15:0] tp_cpu_addr = 16'd0;
    reg        tp_m1 = 1'b0;
    reg        tp_rom_en = 1'b1;
    reg        tp_ear_rd = 1'b0;
    wire       tp_dout_en;
    wire [7:0] tp_dout;

    smart_tape u_tape (
        .reset(tp_rst),
        .clk_sys(clk_sys),
        .ce(tp_ce),
        .mode48k(1'b0),
        .turbo(tp_turbo),
        .pause(tp_pause),
        .prev(tp_prev),
        .next(tp_next),
        .led(tp_led),
        .active(tp_active),
        .available(tp_avail),
        .buff_rd_en(tp_buff_rd_en),
        .buff_rd(tp_rd),
        .buff_addr(tp_addr),
        .buff_din(tp_din),
        .ioctl_download(tp_dl),
        .tape_mode(tp_mode),
        .tape_size(tp_size),
        .req_hdr(tp_req_hdr),
        .audio_out(tp_aout),
        .addr(tp_cpu_addr),
        .m1(tp_m1),
        .rom_en(tp_rom_en),
        .ear_rd(tp_ear_rd),
        .dout_en(tp_dout_en),
        .dout(tp_dout)
    );

    reg [7:0] tap_mem[0:63];
    reg       tp_buff_rd_en = 1'b0;
    always @(posedge clk_sys) begin
        tp_buff_rd_en <= ~tp_buff_rd_en;
        if (tp_rd) tp_din <= tap_mem[tp_addr[5:0]];
    end

    // -------------------------------------------------------------------------
    // 4. wd1793 DUT
    // -------------------------------------------------------------------------
    reg        wd_rst = 1'b1;
    reg        wd_ce = 1'b1;
    reg        wd_en = 1'b1;
    reg        wd_rd = 1'b0;
    reg        wd_wr = 1'b0;
    reg  [1:0] wd_addr = 2'd0;
    reg  [7:0] wd_din = 8'd0;
    wire [7:0] wd_dout;
    wire       wd_busy;

    wd1793 #(.RWMODE(0), .EDSK(0)) u_wd (
        .clk_sys(clk_sys),
        .ce(wd_ce),
        .reset(wd_rst),
        .io_en(wd_en),
        .rd(wd_rd),
        .wr(wd_wr),
        .addr(wd_addr),
        .din(wd_din),
        .dout(wd_dout),
        .drq(),
        .intrq(),
        .busy(wd_busy),
        .wp(1'b0),
        .size_code(3'd2),
        .layout(1'b0),
        .side(1'b0),
        .ready(1'b1),
        .img_mounted(1'b0),
        .img_size(20'd655360),
        .prepare(),
        .sd_lba(),
        .sd_rd(),
        .sd_wr(),
        .sd_ack(1'b0),
        .sd_buff_addr(9'd0),
        .sd_buff_dout(8'd0),
        .sd_buff_din(),
        .sd_buff_wr(1'b0),
        .input_active(1'b0),
        .input_addr(20'd0),
        .input_data(8'd0),
        .input_wr(1'b0),
        .buff_addr(),
        .buff_read(),
        .buff_din(8'd0)
    );

    task wd_write(input [1:0] a, input [7:0] v);
        begin
            wd_addr <= a; wd_din <= v; wd_wr <= 1'b1;
            @(posedge clk_sys);
            @(posedge clk_sys);
            wd_wr <= 1'b0;
            @(posedge clk_sys);
        end
    endtask

    task wd_read(input [1:0] a, output [7:0] v);
        begin
            wd_addr <= a; wd_rd <= 1'b1;
            @(posedge clk_sys);
            v = wd_dout;
            wd_rd <= 1'b0;
            @(posedge clk_sys);
        end
    endtask

    // -------------------------------------------------------------------------
    // Main verification sequence
    // -------------------------------------------------------------------------
    integer i, t;
    reg [16:0] ref_lfsr;
    reg  [7:0] rd_tmp;
    reg [31:0] rd_tmp_32;
    reg  [7:0] v7, v8;
    integer    ay_wr_count;
    reg [7:0]  ay_seen_regs[0:15];
    reg [7:0]  ay_seen_sel;
    reg        ay_seen_latch;
    reg [3:0]  ay_cur_addr;
    reg        prev_ay_wr;

    initial begin
        for (i = 0; i < 131072; i = i + 1) ram_mem[i] = 8'hFF;
        for (i = 0; i < 64; i = i + 1) tap_mem[i] = 8'd0;

        repeat (6) @(posedge clk_sys);

        // ---- Check 4: wd1793 reset, SEEK, Type I error clear, STEP clamp, READ ADDRESS ----
        wd_rst <= 1'b0;
        repeat (4) @(posedge clk_sys);
        wd_read(2'd2, rd_tmp); // A_SECTOR
        if (rd_tmp !== 8'h01) begin
            $display("M3_TIER2 FAIL: wd1793 reset sector=%0h expected 01", rd_tmp);
            $fatal(1);
        end
        wd_write(2'd0, 8'hE0); // READ TRACK sets s_seekerr
        for (t = 0; t < 5000 && wd_busy; t = t + 1) @(posedge clk_sys);
        wd_read(2'd0, rd_tmp);
        if (!(rd_tmp & 8'h10)) begin
            $display("M3_TIER2 FAIL: wd1793 expected seekerr bit from READ TRACK");
            $fatal(1);
        end
        // STEP-OUT at track 0 must clamp to 0 (not wrap to 255)
        wd_write(2'd0, 8'h70); // STEP-OUT + UPDATE track
        for (t = 0; t < 5000 && wd_busy; t = t + 1) @(posedge clk_sys);
        wd_read(2'd1, rd_tmp); // A_TRACK
        if (rd_tmp !== 8'h00) begin
            $display("M3_TIER2 FAIL: wd1793 STEP-OUT wrapped track=%0d", rd_tmp);
            $fatal(1);
        end
        // SEEK to track 12 must clear errors and update wdreg_track
        wd_write(2'd3, 8'd12);
        wd_write(2'd0, 8'h10);
        for (t = 0; t < 5000 && wd_busy; t = t + 1) @(posedge clk_sys);
        wd_read(2'd0, rd_tmp);
        if (rd_tmp & 8'h1C) begin
            $display("M3_TIER2 FAIL: wd1793 Type I SEEK did not clear error bits (%0h)", rd_tmp);
            $fatal(1);
        end
        wd_read(2'd1, rd_tmp);
        if (rd_tmp !== 8'd12) begin
            $display("M3_TIER2 FAIL: wd1793 SEEK left stale wdreg_track=%0d", rd_tmp);
            $fatal(1);
        end
        // READ ADDRESS must update wdreg_sector <= disk_track
        wd_write(2'd0, 8'hC0);
        for (t = 0; t < 5000 && wd_busy; t = t + 1) @(posedge clk_sys);
        wd_read(2'd2, rd_tmp);
        if (rd_tmp !== 8'd12) begin
            $display("M3_TIER2 FAIL: wd1793 READ ADDRESS sector=%0d expected 12", rd_tmp);
            $fatal(1);
        end

        // ---- Check 2: YM2149 Port B, LFSR bit0^bit3, R13 env_reset, monotonic volume & Turbosound ----
        ym_rst <= 1'b0; ym_ce <= 1'b1;
        repeat (4) @(posedge clk_aud);
        if (^ym_do === 1'bx || ^ym_a === 1'bx || ^ts_l === 1'bx || ^ts_r === 1'bx) begin
            $display("M3_TIER2 FAIL: X state detected after audio reset");
            $fatal(1);
        end
        ym_write_reg(8'd7, 8'h3F); // Port A & B input
        ym_read_reg(8'd15, rd_tmp);
        if (rd_tmp !== 8'h55) begin
            $display("M3_TIER2 FAIL: YM2149 Port B input=%0h expected 55", rd_tmp);
            $fatal(1);
        end
        ym_write_reg(8'd15, 8'h0F);
        ym_write_reg(8'd7, 8'hBF); // Port B output (bit 7 = 1), Port A input
        ym_read_reg(8'd15, rd_tmp);
        if (rd_tmp !== 8'h05) begin
            $display("M3_TIER2 FAIL: YM2149 Port B output read=%0h expected 05 (bug used IOA_in)", rd_tmp);
            $fatal(1);
        end
        // Volume monotonicity check: vol 7 vs vol 8
        ym_write_reg(8'd7, 8'h3F); // tone/noise off -> all 1s output -> level selects amplitude
        ym_write_reg(8'd8, 8'd7); repeat (4) @(posedge clk_aud); v7 = ym_a;
        ym_write_reg(8'd8, 8'd8); repeat (4) @(posedge clk_aud); v8 = ym_a;
        if (v8 <= v7) begin
            $display("M3_TIER2 FAIL: YM2149 non-monotonic vol[8]=%0h <= vol[7]=%0h", v8, v7);
            $fatal(1);
        end
        // LFSR bit0^bit3 check (noise enabled only on ch A, R6=1) via pin ym_a
        ym_rst <= 1'b1; @(posedge clk_aud); ym_rst <= 1'b0;
        ym_write_reg(8'd8, 8'd15);
        ym_write_reg(8'd6, 8'd1);
        ym_write_reg(8'd7, 8'h37); // ch A noise enabled, tone off
        // Align to first FF->00 transition (occurs after 17 noise ticks of 1s)
        t = 0;
        while ((ym_a !== 8'hFF) && (t < 400)) begin @(posedge clk_aud); t = t + 1; end
        while ((ym_a !== 8'h00) && (t < 800)) begin @(posedge clk_aud); t = t + 1; end
        if (ym_a !== 8'h00) begin
            $display("M3_TIER2 FAIL: YM2149 LFSR never dropped from FF to 00");
            $fatal(1);
        end
        // Advance ref_lfsr from 17'h1FFFF to the first zero at bit[0]
        ref_lfsr = 17'h1FFFF;
        for (i = 0; i < 32 && ref_lfsr[0]; i = i + 1) begin
            ref_lfsr = {(ref_lfsr[0] ^ ref_lfsr[3] ^ ~(|ref_lfsr)), ref_lfsr[16:1]};
        end
        // Shift once more (the same noise tick that latched 0 into noise_gen_op)
        ref_lfsr = {(ref_lfsr[0] ^ ref_lfsr[3] ^ ~(|ref_lfsr)), ref_lfsr[16:1]};
        for (i = 0; i < 40; i = i + 1) begin
            repeat (16) @(posedge clk_aud);
            if ((ym_a == 8'hFF) !== ref_lfsr[0]) begin
                $display("M3_TIER2 FAIL: YM2149 LFSR mismatch at noise step %0d got=%b exp=%b",
                         i, (ym_a == 8'hFF), ref_lfsr[0]);
                $fatal(1);
            end
            ref_lfsr = {(ref_lfsr[0] ^ ref_lfsr[3] ^ ~(|ref_lfsr)), ref_lfsr[16:1]};
        end

        // R13 buzz phase reset check: reload R13 3/4 through env period must give full ~160 cycles
        ym_write_reg(8'd7, 8'h3F);
        ym_write_reg(8'd8, 8'h10); // ch A envelope mode
        ym_write_reg(8'd11, 8'd20);
        ym_write_reg(8'd12, 8'd0);
        ym_write_reg(8'd13, 8'h08); // sawtooth down: starts at 31 (ym_a==8'hFF)
        t = 0;
        while ((ym_a == 8'hFF) && (t < 400)) begin @(posedge clk_aud); t = t + 1; end
        repeat (120) @(posedge clk_aud); // 3/4 into next 160-cycle step
        ym_write_reg(8'd13, 8'h08);
        t = 0;
        while ((ym_a == 8'hFF) && (t < 400)) begin @(posedge clk_aud); t = t + 1; end
        if (t < 130 || t > 200) begin
            $display("M3_TIER2 FAIL: YM2149 R13 write did not reset env_gen_cnt (drop_cycles=%0d)", t);
            $fatal(1);
        end

        // Turbosound dual-chip unclipped PSG sum + BC latch check
        ts_rst <= 1'b0;
        repeat (6) @(posedge clk_aud);
        ts_write(1'b1, 8'hFF); ts_write(1'b1, 8'd7); ts_write(1'b0, 8'h3F);
        ts_write(1'b1, 8'd8);  ts_write(1'b0, 8'd15);
        ts_write(1'b1, 8'd9);  ts_write(1'b0, 8'd15);
        ts_write(1'b1, 8'hFE); ts_write(1'b1, 8'd7); ts_write(1'b0, 8'h3F);
        ts_write(1'b1, 8'd8);  ts_write(1'b0, 8'd15);
        ts_write(1'b1, 8'd9);  ts_write(1'b0, 8'd15);
        repeat (8) @(posedge clk_aud);
        if (ts_l < 12'd1400) begin
            $display("M3_TIER2 FAIL: Turbosound dual-chip PSG clipped (ts_l=%0d expected >=1400)", ts_l);
            $fatal(1);
        end

        // ---- Check 1a: 48K .sna ----
        sl_sna <= 1'b1; sl_dl <= 1'b1;
        @(posedge clk_sys);
        for (i = 0; i < 27; i = i + 1) begin
            rd_tmp = (i == 0) ? 8'h3F : (i == 19) ? 8'h04 : (i == 21) ? 8'h34 : (i == 22) ? 8'h12 :
                     (i == 23) ? 8'h00 : (i == 24) ? 8'hFF : (i == 25) ? 8'h02 : (i == 26) ? 8'h03 : 8'h00;
            snap_send_byte(i[24:0], rd_tmp);
        end
        for (i = 0; i < 49152; i = i + 1) begin
            rd_tmp = (i == 0) ? 8'hB5 : (i == 16384) ? 8'hB2 : (i == 32768) ? 8'hB0 : 8'h00;
            snap_send_byte(25'd27 + i[24:0], rd_tmp);
        end
        snap_finish;
        if (sl_hw !== A_ZX48 || sl_reg[79:64] !== 16'h0072 || sl_reg[211:210] !== 2'b10 || sl_border !== 3'd3 ||
            ram_mem[{3'd5, 14'd0}] !== 8'hB5 || ram_mem[{3'd2, 14'd0}] !== 8'hB2 || ram_mem[{3'd0, 14'd0}] !== 8'hB0) begin
            $display("M3_TIER2 FAIL: 48K .sna mismatch hw=%0d PC=%0h IFF=%b", sl_hw, sl_reg[79:64], sl_reg[211:210]);
            $fatal(1);
        end

        // ---- Check 1b: 128K .sna (top_bank=3, 131,103 B) ----
        sl_cpu_rst_ready <= 1'b0; sl_hw_ack <= 5'd0;
        for (i = 0; i < 131072; i = i + 1) ram_mem[i] = 8'hEE;
        sl_sna <= 1'b1; sl_dl <= 1'b1;
        @(posedge clk_sys);
        for (i = 0; i < 27; i = i + 1)
            snap_send_byte(i[24:0], (i == 19) ? 8'h04 : (i == 26) ? 8'h05 : 8'h00);
        for (i = 0; i < 49152; i = i + 1) begin
            rd_tmp = (i == 0) ? 8'hC5 : (i == 16384) ? 8'hC2 : (i == 32768) ? 8'hC3 :
                     (i == 49151) ? 8'hD3 : 8'h33;
            snap_send_byte(25'd27 + i[24:0], rd_tmp);
        end
        snap_send_byte(25'd49179, 8'h34); // PCL
        snap_send_byte(25'd49180, 8'h12); // PCH
        snap_send_byte(25'd49181, 8'h13); // 7FFD (bank 3 paged)
        snap_send_byte(25'd49182, 8'h00); // TRDOS off
        // Remaining 5 banks in ascending order skipping {2, 5, 3}: 0, 1, 4, 6, 7
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd49183 + i[24:0], 8'hA0);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd65567 + i[24:0], 8'hA1);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd81951 + i[24:0], 8'hA4);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd98335 + i[24:0], 8'hA6);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd114719 + i[24:0], 8'hA7);
        snap_finish;
        if (sl_hw !== A_ZX128 || sl_reg[79:64] !== 16'h1234 || sl_reg[211:210] !== 2'b11 || sl_7ffd !== 8'h13 ||
            ram_mem[{3'd5, 14'd0}] !== 8'hC5 || ram_mem[{3'd2, 14'd0}] !== 8'hC2 ||
            ram_mem[{3'd3, 14'd0}] !== 8'hC3 || ram_mem[{3'd3, 14'h3FFF}] !== 8'hD3 ||
            ram_mem[{3'd0, 14'd10}] !== 8'hA0 || ram_mem[{3'd1, 14'd10}] !== 8'hA1 ||
            ram_mem[{3'd4, 14'd10}] !== 8'hA4 || ram_mem[{3'd6, 14'd10}] !== 8'hA6 ||
            ram_mem[{3'd7, 14'd10}] !== 8'hA7) begin
            $display("M3_TIER2 FAIL: 128K .sna (bank3) mismatch b3=%0h/%0h b0=%0h b7=%0h PC=%0h",
                     ram_mem[{3'd3, 14'd0}], ram_mem[{3'd3, 14'h3FFF}],
                     ram_mem[{3'd0, 14'd10}], ram_mem[{3'd7, 14'd10}], sl_reg[79:64]);
            $fatal(1);
        end

        // ---- Check 1c: 128K .sna (top_bank=5, 147,487 B 6-bank layout) ----
        sl_hw_ack <= 5'd0;
        sl_sna <= 1'b1; sl_dl <= 1'b1;
        @(posedge clk_sys);
        for (i = 0; i < 27; i = i + 1) snap_send_byte(i[24:0], 8'h00);
        for (i = 0; i < 49152; i = i + 1) snap_send_byte(25'd27 + i[24:0], 8'h44);
        snap_send_byte(25'd49179, 8'h78);
        snap_send_byte(25'd49180, 8'h56);
        snap_send_byte(25'd49181, 8'h05); // bank 5 paged -> remaining 6 banks: 0,1,3,4,6,7
        snap_send_byte(25'd49182, 8'h00);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd49183  + i[24:0], 8'hE0);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd65567  + i[24:0], 8'hE1);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd81951  + i[24:0], 8'hE3);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd98335  + i[24:0], 8'hE4);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd114719 + i[24:0], 8'hE6);
        for (i = 0; i < 16384; i = i + 1) snap_send_byte(25'd131103 + i[24:0], 8'hE7);
        snap_finish;
        if (sl_reg[79:64] !== 16'h5678 || sl_7ffd !== 8'h05 ||
            ram_mem[{3'd0, 14'd5}] !== 8'hE0 || ram_mem[{3'd1, 14'd5}] !== 8'hE1 ||
            ram_mem[{3'd3, 14'd5}] !== 8'hE3 || ram_mem[{3'd4, 14'd5}] !== 8'hE4 ||
            ram_mem[{3'd6, 14'd5}] !== 8'hE6 || ram_mem[{3'd7, 14'd5}] !== 8'hE7) begin
            $display("M3_TIER2 FAIL: 128K .sna (bank5 6-bank) mismatch");
            $fatal(1);
        end

        // ---- Check 1d: .z80 v3 AY 16-register + R_sel restore ----
        sl_hw_ack <= 5'd0; ay_wr_count = 0; ay_seen_latch = 1'b0; prev_ay_wr = 1'b0;
        for (i = 0; i < 16; i = i + 1) ay_seen_regs[i] = 8'h00;
        sl_sna <= 1'b0; sl_dl <= 1'b1;
        @(posedge clk_sys);
        for (i = 0; i < 87; i = i + 1) begin
            rd_tmp = (i == 6 || i == 7) ? 8'h00 :
                     (i == 30) ? 8'd55 : (i == 31) ? 8'd0 :
                     (i == 32) ? 8'h00 : (i == 33) ? 8'h40 :
                     (i == 34) ? 8'd4  : (i == 35) ? 8'h10 :
                     (i == 38) ? 8'h0A :
                     (i >= 39 && i <= 54) ? (8'h20 + (i[7:0] - 8'd39)) : 8'h00;
            snap_send_byte(i[24:0], rd_tmp);
        end
        // 1 uncompressed 16 KiB block for page 8 (4000-7FFF) marker
        snap_send_byte(25'd87, 8'hFF); snap_send_byte(25'd88, 8'hFF); snap_send_byte(25'd89, 8'd8);
        snap_send_byte(25'd90, 8'h77);
        snap_finish;
        for (t = 0; t < 800; t = t + 1) begin
            @(posedge clk_sys);
            if (!prev_ay_wr && sl_ay_wr) begin
                ay_wr_count = ay_wr_count + 1;
                if (sl_ay_bc) begin
                    if (ay_wr_count == 33) begin
                        ay_seen_latch = 1'b1;
                        ay_seen_sel = sl_ay_data;
                    end else begin
                        ay_cur_addr = sl_ay_data[3:0];
                    end
                end else begin
                    ay_seen_regs[ay_cur_addr] = sl_ay_data;
                end
            end
            prev_ay_wr = sl_ay_wr;
        end
        if (ay_wr_count != 33 || !ay_seen_latch || ay_seen_sel !== 8'h0A) begin
            $display("M3_TIER2 FAIL: .z80 AY restore count=%0d latch=%b sel=%0h", ay_wr_count, ay_seen_latch, ay_seen_sel);
            $fatal(1);
        end
        for (i = 0; i < 16; i = i + 1) begin
            if (ay_seen_regs[i] !== (8'h20 + i[7:0])) begin
                $display("M3_TIER2 FAIL: .z80 AY R%0d=%0h expected %0h", i, ay_seen_regs[i], 8'h20 + i[7:0]);
                $fatal(1);
            end
        end

        // ---- Check 3: smart_tape custom-loader .tap auto-resume (#83) ----
        // Block 1: hdr len=2 (0x02, 0x00), flag=0xFF, data=0xAA -> blk_type=1 pauses at block 2
        // Block 2: hdr len=2 (0x02, 0x00), flag=0xFF, data=0x55
        tap_mem[0] = 8'h02; tap_mem[1] = 8'h00; tap_mem[2] = 8'hFF; tap_mem[3] = 8'hAA;
        tap_mem[4] = 8'h02; tap_mem[5] = 8'h00; tap_mem[6] = 8'hFF; tap_mem[7] = 8'h55;
        tp_rst <= 1'b0; tp_dl <= 1'b1; tp_size <= 25'd8; tp_mode <= 2'd0;
        repeat (4) @(posedge clk_sys);
        tp_dl <= 1'b0;
        repeat (4) @(posedge clk_sys);
        // Trigger ROM stdload (M1 at 0x05ED) once so block 1 starts playing, then drop rom_en
        tp_cpu_addr <= 16'h05ED; tp_rom_en <= 1'b1; tp_m1 <= 1'b1; @(posedge clk_sys); tp_m1 <= 1'b0;
        @(posedge clk_sys); tp_ce <= 1'b1;
        repeat (6) @(posedge clk_sys);
        tp_cpu_addr <= 16'h8000; tp_rom_en <= 1'b0; tp_m1 <= 1'b1; @(posedge clk_sys); tp_m1 <= 1'b0;
        // Wait for block 1 to play out and auto-pause on blk_type==1
        for (t = 0; t < 40000 && !tp_active; t = t + 1) @(posedge clk_sys);
        if (!tp_active) begin
            $display("M3_TIER2 FAIL: tape block 1 did not become active");
            $fatal(1);
        end
        for (t = 0; t < 12000000 && tp_active; t = t + 1) @(posedge clk_sys);
        if (tp_active) begin
            $display("M3_TIER2 FAIL: tape block 1 did not auto-pause at block end");
            $fatal(1);
        end
        // 8 sparse/windowed ROM KEY-SCAN pulses followed by >512 cycle idle window must NOT resume
        for (i = 0; i < 8; i = i + 1) begin
            tp_ear_rd <= 1'b1; @(posedge clk_sys); @(posedge clk_sys);
            tp_ear_rd <= 1'b0; repeat (10) @(posedge clk_sys);
        end
        repeat (600) @(posedge clk_sys);
        if (tp_active) begin
            $display("M3_TIER2 FAIL: 8-pulse KEY-SCAN falsely resumed tape");
            $fatal(1);
        end
        // 36 tight #FE reads (custom tape loader) MUST resume playback
        for (i = 0; i < 36; i = i + 1) begin
            tp_ear_rd <= 1'b1; @(posedge clk_sys); @(posedge clk_sys);
            tp_ear_rd <= 1'b0; repeat (8) @(posedge clk_sys);
        end
        repeat (10) @(posedge clk_sys);
        if (!tp_active) begin
            $display("M3_TIER2 FAIL: custom-loader tight #FE reads did not auto-resume tape");
            $fatal(1);
        end
        // Manual pause sets auto_blk=1 -> 40 tight #FE reads must NOT override manual pause
        tp_pause <= 1'b1; repeat (4) @(posedge clk_sys); tp_pause <= 1'b0; repeat (4) @(posedge clk_sys);
        if (tp_active) begin
            $display("M3_TIER2 FAIL: manual pause failed to stop tape");
            $fatal(1);
        end
        for (i = 0; i < 40; i = i + 1) begin
            tp_ear_rd <= 1'b1; @(posedge clk_sys); @(posedge clk_sys);
            tp_ear_rd <= 1'b0; repeat (8) @(posedge clk_sys);
        end
        repeat (10) @(posedge clk_sys);
        if (tp_active) begin
            $display("M3_TIER2 FAIL: tight #FE reads overrode manual pause");
            $fatal(1);
        end

        // ---- Check 5: filenameram KB-008 1-word-lag bridge read + 0x0192 openfile ----
        // Write "tesA" (LE word 0) and "z80\0" (LE word 1) and flags=0 (word 64) on clk_sys
        @(posedge clk_sys); of_fn_addr <= 7'd0; of_fn_din <= 32'h41736574; of_fn_wr <= 1'b1;
        @(posedge clk_sys); of_fn_wr <= 1'b0;
        @(posedge clk_sys); of_fn_addr <= 7'd1; of_fn_din <= 32'h0030387A; of_fn_wr <= 1'b1;
        @(posedge clk_sys); of_fn_wr <= 1'b0;
        @(posedge clk_sys); of_fn_addr <= 7'd64; of_fn_din <= 32'h00000000; of_fn_wr <= 1'b1;
        @(posedge clk_sys); of_fn_wr <= 1'b0;

        // Release core_bridge_cmd via host cmd 0x0011
        repeat (4) @(negedge clk_74a);
        of_bridge_addr <= 32'hF8000000; of_bridge_wr_data <= 32'h434D_0011; of_bridge_wr <= 1'b1;
        @(negedge clk_74a); of_bridge_wr <= 1'b0;
        repeat (12) @(negedge clk_74a);

        // Read 0x70000000..0x70000100 with APF 1-word-lag protocol
        of_bridge_read_1beat(32'h70000000, rd_tmp_32); // primes word 0
        of_bridge_read_1beat(32'h70000004, rd_tmp_32); // captures word 0 ("tesA" big-endian), primes word 1
        if (rd_tmp_32 !== 32'h74657341) begin
            $display("M3_TIER2 FAIL: filenameram word 0 got=0x%08x expected 0x74657341", rd_tmp_32);
            $fatal(1);
        end
        of_bridge_read_1beat(32'h70000100, rd_tmp_32); // captures word 1 ("z80\0"), primes word 64
        if (rd_tmp_32 !== 32'h7A383000) begin
            $display("M3_TIER2 FAIL: filenameram word 1 got=0x%08x expected 0x7A383000", rd_tmp_32);
            $fatal(1);
        end
        of_bridge_read_1beat(32'h70000104, rd_tmp_32); // captures word 64 (flags=0)
        if (rd_tmp_32 !== 32'h00000000) begin
            $display("M3_TIER2 FAIL: filenameram flags word 64 got=0x%08x expected 0", rd_tmp_32);
            $fatal(1);
        end

        // Trigger 0x0192 (openfile) for slot 4, param struct 0x70000000 and verify cmd + error code 3
        while (!of_idle) @(negedge clk_74a);
        @(negedge clk_74a);
        of_slot_id <= 16'h0004; of_param_ptr <= 32'h70000000; of_openfile_req <= 1'b1; of_wstrb <= 1'b1;
        @(negedge clk_74a);
        of_wstrb <= 1'b0;
        repeat (6) @(negedge clk_74a);
        of_openfile_req <= 1'b0;
        // Poll target_0 (word 0), target_20 (word 0x20), target_24 (word 0x24) with 1-word-lag
        of_bridge_read_1beat(32'hF8001000, rd_tmp_32);
        of_bridge_read_1beat(32'hF8001020, rd_tmp_32);
        if (rd_tmp_32 !== 32'h636D_0192) begin
            $display("M3_TIER2 FAIL: expected target_0=0x636D0192 got=0x%08x", rd_tmp_32);
            $fatal(1);
        end
        of_bridge_read_1beat(32'hF8001024, rd_tmp_32);
        if (rd_tmp_32 !== 32'h0000_0004) begin
            $display("M3_TIER2 FAIL: expected target_20=0x4 got=0x%08x", rd_tmp_32);
            $fatal(1);
        end
        of_bridge_read_1beat(32'hF8001000, rd_tmp_32);
        if (rd_tmp_32 !== 32'h7000_0000) begin
            $display("M3_TIER2 FAIL: expected target_24=0x70000000 got=0x%08x", rd_tmp_32);
            $fatal(1);
        end
        // Acknowledge with error=3 (file not found) and check of_err
        @(negedge clk_74a);
        of_bridge_addr <= 32'hF8001000; of_bridge_wr_data <= 32'h6F6B_0003; of_bridge_wr <= 1'b1;
        @(negedge clk_74a); of_bridge_wr <= 1'b0;
        for (t = 0; t < 20 && !of_done; t = t + 1) @(negedge clk_74a);
        if (!of_done || of_err !== 3'd3) begin
            $display("M3_TIER2 FAIL: 0x0192 openfile done=%b err=%0d expected err=3", of_done, of_err);
            $fatal(1);
        end

        $display("M3_TIER2_SIM PASS: snap(48k+128k+z80ay) audio(lfsr+r13+portb+tsfm) tape(resume+manual) wd1793(type1+ra) openfile(0192)");
        $finish;
    end
endmodule
