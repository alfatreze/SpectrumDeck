// Formal CDC & arbitration safety proof for sd_savestate_engine (clk_74a <-> clk_sys).
module savestate_cdc_top (
    input  wire         clk_74a,
    input  wire         pll_locked_74a,
    input  wire         clk_sys,
    input  wire         reset_sys,

    input  wire         savestate_start,
    input  wire         savestate_load,
    input  wire         bridge_wr,
    input  wire         bridge_rd,
    input  wire [31:0]  bridge_addr,
    input  wire [31:0]  bridge_wr_data,

    input  wire         rom_load,
    input  wire         snap_reset,
    input  wire         tape_req,
    input  wire [7:0]   ram_dout,
    input  wire         ram_ready
);
    // Monotonic PLL lock & synchronous sys reset release
    reg pll_seen_74 = 1'b0;
    reg pll_held_74 = 1'b0;
    reg [2:0] rst_cnt_sys = 3'd0;
    reg rst_rel_sys = 1'b0;

    always @(posedge clk_74a) begin
        if (!pll_seen_74) pll_seen_74 <= 1'b1;
        if (pll_locked_74a) pll_held_74 <= 1'b1;
    end
    always @(posedge clk_sys) begin
        if (rst_cnt_sys < 3'd4) rst_cnt_sys <= rst_cnt_sys + 3'd1;
        if (!reset_sys) rst_rel_sys <= 1'b1;
    end
    always @(*) begin
        if (!pll_seen_74) assume(!pll_locked_74a && !savestate_start && !savestate_load);
        if (!pll_locked_74a) assume(!savestate_start && !savestate_load && !bridge_wr && !bridge_rd);
        if (pll_held_74) assume(pll_locked_74a);
        if (rst_cnt_sys < 3'd4) assume(reset_sys);
        if (rst_rel_sys) assume(!reset_sys);
        if (!pll_locked_74a) assume(reset_sys);
    end

    // Realistic pause_z80 contract from core_top.sv (follows ss_pause_req)
    wire ss_pause_req;
    reg  pause_z80 = 1'b0;
    always @(posedge clk_sys) begin
        if (reset_sys) pause_z80 <= 1'b0;
        else           pause_z80 <= ss_pause_req;
    end

    wire        savestate_supported;
    wire [31:0] savestate_addr;
    wire [31:0] savestate_size;
    wire [31:0] savestate_maxloadsize;
    wire        savestate_start_ack, savestate_start_busy, savestate_start_ok, savestate_start_err;
    wire        savestate_load_ack, savestate_load_busy, savestate_load_ok, savestate_load_err;
    wire [31:0] bridge_rd_data;
    wire        ss_bus_active;
    wire [24:0] ss_ram_addr;
    wire [7:0]  ss_ram_din;
    wire        ss_ram_rd, ss_ram_we;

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
        .ext_capture_req      (1'b0),
        .ext_restore_req      (1'b0),
        .ext_busy             (),
        .ext_ok               (),
        .ext_err              (),
        .cpu_reg              (212'd0),
        .page_reg             (8'd0),
        .page_reg_plus3       (8'd0),
        .page_reg_p1024       (8'd0),
        .page_128k            (3'd0),
        .border_color         (3'd0),
        .page_scr_copy        (1'b0),
        .shadow_rom           (1'b0),
        .ear_out              (1'b0),
        .mic_out              (1'b0),
        .status_arch          (5'd0),
        .psg_we               (1'b0),
        .psg_bc               (1'b0),
        .cpu_dout             (8'd0),
        .ss_reg               (),
        .ss_reg_set           (),
        .ss_7ffd              (),
        .ss_1ffd              (),
        .ss_eff7              (),
        .ss_p128k             (),
        .ss_border            (),
        .ss_scr_copy          (),
        .ss_shadow_rom        (),
        .ss_ear_out           (),
        .ss_mic_out           (),
        .ss_hw                (),
        .ss_hwset             (),
        .ss_ay_active         (),
        .ss_ay_wr             (),
        .ss_ay_bc             (),
        .ss_ay_data           (),
        .ss_pause_req         (ss_pause_req),
        .pause_z80            (pause_z80),
        .rom_load             (rom_load),
        .snap_reset           (snap_reset),
        .tape_req             (tape_req),
        .ss_bus_active        (ss_bus_active),
        .ss_ram_addr          (ss_ram_addr),
        .ss_ram_din           (ss_ram_din),
        .ss_ram_rd            (ss_ram_rd),
        .ss_ram_we            (ss_ram_we),
        .ram_dout             (ram_dout),
        .ram_ready            (ram_ready)
    );

    // 1. APF Savestate contract & mutex invariants (clk_74a)
    always @(posedge clk_74a) begin
        assert(savestate_supported == 1'b1);
        assert(savestate_size == 32'h0002_0100);
        assert(savestate_maxloadsize == 32'h0002_1100);
        assert(!(savestate_start_busy && (savestate_start_ok || savestate_start_err)));
        assert(!(savestate_load_busy && (savestate_load_ok || savestate_load_err)));
        assert(!(savestate_start_busy && savestate_load_busy));
    end

    // 2. SDRAM bus arbitration safety (clk_sys): never hijack Z80 / active loader
    always @(posedge clk_sys) begin
        if (ss_bus_active) begin
            assert(pause_z80);
            assert(!rom_load);
            assert(!snap_reset);
            assert(!tape_req);
        end
        assert(!(ss_ram_rd && ss_ram_we));
    end

    // 3. Cover reachable states
    always @(posedge clk_74a) begin
        cover(pll_locked_74a && savestate_start_ack);
        cover(pll_locked_74a && savestate_load_ack);
        cover(pll_locked_74a && savestate_start_busy);
    end
endmodule
