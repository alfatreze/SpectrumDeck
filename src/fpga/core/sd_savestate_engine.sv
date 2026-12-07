// SpectrumDeck unified Save State engine (`clk_74a` APF Memories 00A0/00A4 + `clk_sys` SDRAM DMA).
// Fixed v1 format: 131,328 B (0x0002_0100) at bridge 0x4000_0000 (SDRAM staging 0x200000..0x2200FF):
//   [0x00000..0x000FF] (256 B): Header ("SDSS", v1, cpu_reg[211:0], paging/border/arch, AY0/AY1 shadow)
//   [0x00100..0x200FF] (128 KiB): 128K ZX Spectrum SDRAM banks 0..7 (0x000000..0x01FFFF)
// Reuses cdc_mailbox (PROVED-BY: tests/formal/cdc_mailbox/cdc_mailbox.sby) and 1-bit synch_3 (KB-009).
module sd_savestate_engine #(
    parameter [24:0] SDRAM_BASE = 25'h200000,
    parameter [31:0] BRIDGE_BASE = 32'h4000_0000
) (
    input  wire         clk_74a,
    input  wire         pll_locked_74a,
    input  wire         clk_sys,
    input  wire         reset_sys,

    // APF Savestate Host Command ports (clk_74a)
    output wire         savestate_supported,
    output wire [31:0]  savestate_addr,
    output wire [31:0]  savestate_size,
    output wire [31:0]  savestate_maxloadsize,
    input  wire         savestate_start,
    output reg          savestate_start_ack  = 1'b0,
    output reg          savestate_start_busy = 1'b0,
    output reg          savestate_start_ok   = 1'b0,
    output reg          savestate_start_err  = 1'b0,
    input  wire         savestate_load,
    output reg          savestate_load_ack   = 1'b0,
    output reg          savestate_load_busy  = 1'b0,
    output reg          savestate_load_ok    = 1'b0,
    output reg          savestate_load_err   = 1'b0,

    // APF Bridge Bus window 0x4000_0000..0x4003_FFFF (clk_74a, KB-008 1-word-lag reads)
    input  wire         bridge_wr,
    input  wire         bridge_rd,
    input  wire [31:0]  bridge_addr,
    input  wire [31:0]  bridge_wr_data,
    output wire [31:0]  bridge_rd_data,

    // Hybrid external capture/restore triggers on clk_sys (for future Action Tray slots)
    input  wire         ext_capture_req,
    input  wire         ext_restore_req,
    output wire         ext_busy,
    output reg          ext_ok  = 1'b0,
    output reg          ext_err = 1'b0,

    // Guest state readback (clk_sys)
    input  wire [211:0] cpu_reg,
    input  wire [7:0]   page_reg,
    input  wire [7:0]   page_reg_plus3,
    input  wire [7:0]   page_reg_p1024,
    input  wire [2:0]   page_128k,
    input  wire [2:0]   border_color,
    input  wire         page_scr_copy,
    input  wire         shadow_rom,
    input  wire         ear_out,
    input  wire         mic_out,
    input  wire [4:0]   status_arch,

    // Turbosound/AY register write snoop (clk_sys)
    input  wire         psg_we,
    input  wire         psg_bc,
    input  wire [7:0]   cpu_dout,

    // Guest state restore outputs (clk_sys)
    output reg  [211:0] ss_reg         = 212'd0,
    output reg          ss_reg_set     = 1'b0,
    output reg  [7:0]   ss_7ffd        = 8'd0,
    output reg  [7:0]   ss_1ffd        = 8'd0,
    output reg  [7:0]   ss_eff7        = 8'd0,
    output reg  [2:0]   ss_p128k       = 3'd0,
    output reg  [2:0]   ss_border      = 3'd0,
    output reg          ss_scr_copy    = 1'b0,
    output reg          ss_shadow_rom  = 1'b0,
    output reg          ss_ear_out     = 1'b0,
    output reg          ss_mic_out     = 1'b0,
    output reg  [4:0]   ss_hw          = 5'd0,
    output reg          ss_hwset       = 1'b0,
    output reg          ss_ay_active   = 1'b0,
    output reg          ss_ay_wr       = 1'b0,
    output reg          ss_ay_bc       = 1'b0,
    output reg  [7:0]   ss_ay_data     = 8'd0,

    // SDRAM & Z80 Pause interface (clk_sys)
    output wire         ss_pause_req,
    input  wire         pause_z80,
    input  wire         rom_load,
    input  wire         snap_reset,
    input  wire         tape_req,
    output wire         ss_bus_active,
    output reg  [24:0]  ss_ram_addr    = 25'd0,
    output reg  [7:0]   ss_ram_din     = 8'd0,
    output reg          ss_ram_rd      = 1'b0,
    output reg          ss_ram_we      = 1'b0,
    input  wire [7:0]   ram_dout,
    input  wire         ram_ready
);

    localparam [31:0] SS_SIZE_BYTES  = 32'h0002_0100; // 256 B header + 131,072 B RAM = 32,832 words
    localparam [31:0] SS_MAX_LOAD    = 32'h0002_1100; // +0x1000 padding tolerance (KB-016)
    localparam [15:0] SS_MAX_WORDS   = 16'd32832;
    localparam [8:0]  SS_MAX_BLOCKS  = 9'd256;        // blocks 0..256 (128 words/block)
    localparam [31:0] SS_MAGIC_BE    = 32'h53445353;  // "SDSS"
    localparam [31:0] SS_VERSION_LE  = 32'h01000000;  // LE uint32(1) inside big-endian word

    assign savestate_supported   = 1'b1;
    assign savestate_addr        = BRIDGE_BASE;
    assign savestate_size        = SS_SIZE_BYTES;
    assign savestate_maxloadsize = SS_MAX_LOAD;

    // ------------------------------------------------------------------------
    // Reset synchronizers & CDC handshakes (1-bit synch_3 only, KB-009 safe)
    // ------------------------------------------------------------------------
    // Keep cdc_mailbox resets coupled monotonically to pll_locked_74a (released on clk_sys)
    // so soft Spectrum resets never decouple src/dst toggles inside u_wr_box / u_rd_box.
    wire sys_reset_n = ~reset_sys;
    wire mailbox_dst_rst_n;
    reset_release u_ss_sys_release (
        .clk          (clk_sys),
        .async_reset_n(pll_locked_74a),
        .reset_n      (mailbox_dst_rst_n)
    );
    wire bridge_sel = (bridge_addr[31:18] == BRIDGE_BASE[31:18]);
    wire [15:0] bridge_word_idx = bridge_addr[17:2];
    wire        bridge_word_valid = bridge_sel && (bridge_word_idx < SS_MAX_WORDS);

    // Command toggles (clk_74a -> clk_sys) and completion toggle (clk_sys -> clk_74a)
    reg  start_req_tgl_74    = 1'b0;
    reg  load_req_tgl_74     = 1'b0;
    reg  start_armed_74      = 1'b1;
    reg  load_armed_74       = 1'b1;
    reg  active_op_is_load_74 = 1'b0;
    reg  done_ack_tgl_74     = 1'b0;

    reg  done_tgl_sys        = 1'b0;
    reg  done_err_sys        = 1'b0;

    wire start_req_tgl_sys, load_req_tgl_sys, done_tgl_74;
    synch_3 u_sync_start_req (.i(start_req_tgl_74), .o(start_req_tgl_sys), .clk(clk_sys), .rise(), .fall());
    synch_3 u_sync_load_req  (.i(load_req_tgl_74),  .o(load_req_tgl_sys),  .clk(clk_sys), .rise(), .fall());
    synch_3 u_sync_done_tgl  (.i(done_tgl_sys),     .o(done_tgl_74),       .clk(clk_74a), .rise(), .fall());

    // Read cache metadata (clk_74a) and refill/prefetch mailbox (clk_74a -> clk_sys)
    reg [1:0]  cache_valid        = 2'b00;
    reg [8:0]  cache_tag0         = 9'd0;
    reg [8:0]  cache_tag1         = 9'd0;
    reg [15:0] rd_word_latch      = 16'd0;
    reg        rd_in_range_latch  = 1'b0;
    reg [8:0]  rd_miss_block_74   = 9'd0;
    reg        rd_miss_pend_74    = 1'b0;
    reg        rd_stale_74        = 1'b0;

    // ------------------------------------------------------------------------
    // Dual-port read cache BRAM (256 x 32 = 1 KiB, 1 M10K block)
    // Even blocks (tag[0]==0) live at 0..127; odd blocks (tag[0]==1) at 128..255.
    // ------------------------------------------------------------------------
    wire [7:0]  rd_cache_a_addr = (bridge_rd && bridge_word_valid) ? bridge_addr[9:2] : rd_word_latch[7:0];
    wire [31:0] rd_cache_a_dout;
    reg         rd_cache_b_wr   = 1'b0;
    reg  [7:0]  rd_cache_b_addr = 8'd0;
    reg  [31:0] rd_cache_b_din  = 32'd0;
    wire [31:0] rd_cache_b_dout_unused;

    bram_block_dp #(.DATA(32), .ADDR(8)) u_rd_cache (
        .a_clk (clk_74a),
        .a_wr  (1'b0),
        .a_addr(rd_cache_a_addr),
        .a_din (32'd0),
        .a_dout(rd_cache_a_dout),
        .b_clk (clk_sys),
        .b_wr  (rd_cache_b_wr),
        .b_addr(rd_cache_b_addr),
        .b_din (rd_cache_b_din),
        .b_dout(rd_cache_b_dout_unused)
    );

    // ------------------------------------------------------------------------
    // Write FIFO on clk_74a (64 x 48, 1 M10K via bram_block_dp) + cdc_mailbox -> clk_sys
    // ------------------------------------------------------------------------
    reg [5:0]  wr_fifo_wptr   = 6'd0;
    reg [5:0]  wr_fifo_rptr   = 6'd0;
    reg [6:0]  wr_fifo_count  = 7'd0;
    reg [1:0]  wr_send_state  = 2'd0;
    localparam [1:0] WRS_IDLE = 2'd0, WRS_READ = 2'd1, WRS_MAIL = 2'd2;

    wire        do_wr_push = bridge_wr && bridge_word_valid && (wr_fifo_count < 7'd64);
    wire        do_wr_pop  = (wr_send_state == WRS_READ);
    wire [47:0] wr_fifo_b_dout;
    wire [47:0] wr_fifo_a_dout_unused;

    bram_block_dp #(.DATA(48), .ADDR(6)) u_wr_fifo (
        .a_clk (clk_74a),
        .a_wr  (do_wr_push),
        .a_addr(wr_fifo_wptr),
        .a_din ({bridge_word_idx, bridge_wr_data}),
        .a_dout(wr_fifo_a_dout_unused),
        .b_clk (clk_74a),
        .b_wr  (1'b0),
        .b_addr(wr_fifo_rptr),
        .b_din (48'd0),
        .b_dout(wr_fifo_b_dout)
    );

    reg        wr_box_valid   = 1'b0;
    reg [47:0] wr_box_payload = 48'd0;
    wire       wr_box_ready;
    wire       wr_box_busy    = ~wr_box_ready;
    wire       wr_sys_valid;
    wire [47:0] wr_sys_payload;
    reg        wr_sys_consume = 1'b0;

    cdc_mailbox #(.WIDTH(48)) u_wr_box (
        .src_clk     (clk_74a),
        .src_reset_n (pll_locked_74a),
        .src_valid   (wr_box_valid),
        .src_ready   (wr_box_ready),
        .src_data    (wr_box_payload),
        .dst_clk     (clk_sys),
        .dst_reset_n (mailbox_dst_rst_n),
        .dst_valid   (wr_sys_valid),
        .dst_ready   (wr_sys_consume),
        .dst_data    (wr_sys_payload)
    );

    reg        wr_drain_idle_sys = 1'b1;
    wire       wr_empty_74 = (wr_fifo_count == 7'd0) && !wr_box_valid && !wr_box_busy && (wr_send_state == WRS_IDLE);
    wire       wr_empty_sys;
    synch_3 u_sync_wr_empty (.i(wr_empty_74), .o(wr_empty_sys), .clk(clk_sys), .rise(), .fall());

    // Read-cache refill/prefetch mailbox (clk_74a -> clk_sys -> clk_74a ack)
    reg        rd_box_valid   = 1'b0;
    reg [8:0]  rd_box_tag     = 9'd0;
    wire       rd_box_ready;
    wire       rd_box_busy    = ~rd_box_ready;
    wire       rd_sys_valid;
    wire [8:0] rd_sys_tag;
    reg        rd_sys_consume = 1'b0;

    cdc_mailbox #(.WIDTH(9)) u_rd_box (
        .src_clk     (clk_74a),
        .src_reset_n (pll_locked_74a),
        .src_valid   (rd_box_valid),
        .src_ready   (rd_box_ready),
        .src_data    (rd_box_tag),
        .dst_clk     (clk_sys),
        .dst_reset_n (mailbox_dst_rst_n),
        .dst_valid   (rd_sys_valid),
        .dst_ready   (rd_sys_consume),
        .dst_data    (rd_sys_tag)
    );

    reg       rd_ack_tgl_sys  = 1'b0;
    reg [8:0] rd_ack_tag_sys  = 9'd0;
    wire      rd_ack_tgl_74;
    reg       rd_ack_seen_74  = 1'b0;
    synch_3 u_sync_rd_ack (.i(rd_ack_tgl_sys), .o(rd_ack_tgl_74), .clk(clk_74a), .rise(), .fall());

    reg       rd_req_inflight_74 = 1'b0;
    reg [8:0] rd_req_tag_74      = 9'd0;

    wire rd_hit_latched = rd_in_range_latch &&
        (rd_word_latch[7] ? (cache_valid[1] && (cache_tag1 == rd_word_latch[15:7])) :
                            (cache_valid[0] && (cache_tag0 == rd_word_latch[15:7])));
    assign bridge_rd_data = rd_hit_latched ? rd_cache_a_dout : 32'd0;

    // ------------------------------------------------------------------------
    // clk_74a domain: bridge write FIFO, read cache control, APF 00A0/00A4
    // ------------------------------------------------------------------------
    always @(posedge clk_74a) begin
        savestate_start_ack <= 1'b0;
        savestate_load_ack  <= 1'b0;
        wr_box_valid        <= 1'b0;
        rd_box_valid        <= 1'b0;

        if (!pll_locked_74a) begin
            wr_fifo_wptr         <= 6'd0;
            wr_fifo_rptr         <= 6'd0;
            wr_fifo_count        <= 7'd0;
            wr_send_state        <= WRS_IDLE;
            wr_box_payload       <= 48'd0;
            start_req_tgl_74     <= 1'b0;
            load_req_tgl_74      <= 1'b0;
            start_armed_74       <= 1'b1;
            load_armed_74        <= 1'b1;
            savestate_start_busy <= 1'b0;
            savestate_start_ok   <= 1'b0;
            savestate_start_err  <= 1'b0;
            savestate_load_busy  <= 1'b0;
            savestate_load_ok    <= 1'b0;
            savestate_load_err   <= 1'b0;
            active_op_is_load_74 <= 1'b0;
            done_ack_tgl_74      <= 1'b0;
            cache_valid          <= 2'b00;
            cache_tag0           <= 9'd0;
            cache_tag1           <= 9'd0;
            rd_word_latch        <= 16'd0;
            rd_in_range_latch    <= 1'b0;
            rd_miss_block_74     <= 9'd0;
            rd_miss_pend_74      <= 1'b0;
            rd_req_inflight_74   <= 1'b0;
            rd_req_tag_74        <= 9'd0;
            rd_box_tag           <= 9'd0;
            rd_ack_seen_74       <= 1'b0;
            rd_stale_74          <= 1'b0;
        end else begin
            // 1. Write FIFO push + pop state machine
            if (do_wr_push) begin
                wr_fifo_wptr <= wr_fifo_wptr + 6'd1;
                cache_valid  <= 2'b00;
                if (rd_req_inflight_74) rd_stale_74 <= 1'b1;
            end

            case (wr_send_state)
                WRS_IDLE: begin
                    if (wr_fifo_count != 7'd0 && !wr_box_busy) begin
                        wr_send_state <= WRS_READ;
                    end
                end
                WRS_READ: begin
                    wr_box_payload <= wr_fifo_b_dout;
                    wr_box_valid   <= 1'b1;
                    wr_fifo_rptr   <= wr_fifo_rptr + 6'd1;
                    wr_send_state  <= WRS_MAIL;
                end
                WRS_MAIL: begin
                    if (!wr_box_busy && !wr_box_valid) begin
                        wr_send_state <= WRS_IDLE;
                    end
                end
                default: wr_send_state <= WRS_IDLE;
            endcase

            // Track exact FIFO occupancy considering push and pop on the same edge
            case ({do_wr_push, do_wr_pop})
                2'b10: wr_fifo_count <= wr_fifo_count + 7'd1;
                2'b01: wr_fifo_count <= wr_fifo_count - 7'd1;
                default: ;
            endcase

            // 2. Read cache tracking & background prefetch
            if (rd_ack_tgl_74 != rd_ack_seen_74) begin
                rd_ack_seen_74     <= rd_ack_tgl_74;
                rd_req_inflight_74 <= 1'b0;
                if (rd_stale_74) begin
                    rd_stale_74 <= 1'b0;
                end else if (rd_ack_tag_sys[0] == 1'b0) begin
                    cache_valid[0] <= 1'b1;
                    cache_tag0     <= rd_ack_tag_sys;
                end else begin
                    cache_valid[1] <= 1'b1;
                    cache_tag1     <= rd_ack_tag_sys;
                end
            end

            if (bridge_rd && bridge_sel) begin
                rd_in_range_latch <= (bridge_word_idx < SS_MAX_WORDS);
                rd_word_latch     <= bridge_word_idx;
                if (bridge_word_idx < SS_MAX_WORDS) begin
                    // Cache miss on target half?
                    if (bridge_word_idx[7] ? !(cache_valid[1] && (cache_tag1 == bridge_word_idx[15:7])) :
                                             !(cache_valid[0] && (cache_tag0 == bridge_word_idx[15:7]))) begin
                        rd_miss_block_74 <= bridge_word_idx[15:7];
                        rd_miss_pend_74  <= 1'b1;
                    end else if (bridge_word_idx[15:7] < SS_MAX_BLOCKS) begin
                        // Hit! Prefetch next half if not cached
                        if ((bridge_word_idx[7] == 1'b0) &&
                            !(cache_valid[1] && (cache_tag1 == bridge_word_idx[15:7] + 9'd1)) &&
                            !(rd_req_inflight_74 && (rd_req_tag_74 == bridge_word_idx[15:7] + 9'd1))) begin
                            rd_miss_block_74 <= bridge_word_idx[15:7] + 9'd1;
                            rd_miss_pend_74  <= 1'b1;
                        end else if ((bridge_word_idx[7] == 1'b1) &&
                            !(cache_valid[0] && (cache_tag0 == bridge_word_idx[15:7] + 9'd1)) &&
                            !(rd_req_inflight_74 && (rd_req_tag_74 == bridge_word_idx[15:7] + 9'd1))) begin
                            rd_miss_block_74 <= bridge_word_idx[15:7] + 9'd1;
                            rd_miss_pend_74  <= 1'b1;
                        end
                    end
                end
            end

            if (rd_miss_pend_74 && !rd_req_inflight_74 && !rd_box_busy && !savestate_start_busy && !savestate_load_busy) begin
                if (rd_miss_block_74[0] == 1'b0) cache_valid[0] <= 1'b0;
                else                             cache_valid[1] <= 1'b0;
                rd_box_tag         <= rd_miss_block_74;
                rd_box_valid       <= 1'b1;
                rd_req_tag_74      <= rd_miss_block_74;
                rd_req_inflight_74 <= 1'b1;
                rd_miss_pend_74    <= 1'b0;
            end

            // 3. APF 0x00A0 / 0x00A4 command handshake
            if (!savestate_start) start_armed_74 <= 1'b1;
            if (!savestate_load)  load_armed_74  <= 1'b1;

            if (done_tgl_74 != done_ack_tgl_74) begin
                done_ack_tgl_74 <= done_tgl_74;
                if (active_op_is_load_74) begin
                    savestate_load_busy <= 1'b0;
                    savestate_load_ok   <= !done_err_sys;
                    savestate_load_err  <= done_err_sys;
                end else begin
                    savestate_start_busy <= 1'b0;
                    savestate_start_ok   <= !done_err_sys;
                    savestate_start_err  <= done_err_sys;
                    if (!done_err_sys) begin
                        cache_valid <= 2'b11;
                        cache_tag0  <= 9'd0;
                        cache_tag1  <= 9'd1;
                    end
                end
            end else if (savestate_start && start_armed_74 && !savestate_start_busy && !savestate_load_busy) begin
                start_armed_74       <= 1'b0;
                savestate_start_ack  <= 1'b1;
                savestate_start_busy <= 1'b1;
                savestate_start_ok   <= 1'b0;
                savestate_start_err  <= 1'b0;
                active_op_is_load_74 <= 1'b0;
                cache_valid          <= 2'b00;
                rd_miss_pend_74      <= 1'b0;
                if (rd_req_inflight_74) rd_stale_74 <= 1'b1;
                start_req_tgl_74     <= ~start_req_tgl_74;
            end else if (savestate_load && load_armed_74 && !savestate_start_busy && !savestate_load_busy) begin
                load_armed_74        <= 1'b0;
                savestate_load_ack   <= 1'b1;
                savestate_load_busy  <= 1'b1;
                savestate_load_ok    <= 1'b0;
                savestate_load_err   <= 1'b0;
                active_op_is_load_74 <= 1'b1;
                cache_valid          <= 2'b00;
                rd_miss_pend_74      <= 1'b0;
                if (rd_req_inflight_74) rd_stale_74 <= 1'b1;
                load_req_tgl_74      <= ~load_req_tgl_74;
            end
        end
    end

    // ------------------------------------------------------------------------
    // clk_sys domain: AY shadow snoop + SDRAM Capture/Restore/Bridge DMA FSM
    // ------------------------------------------------------------------------
    reg       ay_select_s   = 1'b1;
    reg [3:0] ay0_sel_s     = 4'd0;
    reg [3:0] ay1_sel_s     = 4'd0;
    reg [7:0] ay0_regs_s [0:15];
    reg [7:0] ay1_regs_s [0:15];
    reg       old_psg_we    = 1'b0;

    integer ay_i;
    initial begin
        for (ay_i = 0; ay_i < 16; ay_i = ay_i + 1) begin
            ay0_regs_s[ay_i] = 8'd0;
            ay1_regs_s[ay_i] = 8'd0;
        end
    end

    // Restore AY staging registers
    reg       rst_ay_select_s = 1'b1;
    reg [3:0] rst_ay0_sel_s   = 4'd0;
    reg [3:0] rst_ay1_sel_s   = 4'd0;
    reg [7:0] rst_ay0_regs [0:15];
    reg [7:0] rst_ay1_regs [0:15];

    // Captured snapshot header registers (frozen once pause_z80 settles)
    reg [211:0] cap_cpu_reg    = 212'd0;
    reg [7:0]   cap_7ffd       = 8'd0;
    reg [7:0]   cap_1ffd       = 8'd0;
    reg [7:0]   cap_eff7       = 8'd0;
    reg [2:0]   cap_p128k      = 3'd0;
    reg [2:0]   cap_border     = 3'd0;
    reg [3:0]   cap_misc       = 4'd0;
    reg [4:0]   cap_arch       = 5'd0;
    reg         cap_ay_sel_cur = 1'b1;
    reg [3:0]   cap_ay0_sel    = 4'd0;
    reg [3:0]   cap_ay1_sel    = 4'd0;
    reg [7:0]   cap_ay0_regs [0:15];
    reg [7:0]   cap_ay1_regs [0:15];

    // Combinational header byte lookup for header capture [0..255]
    function [7:0] header_byte(input [7:0] idx);
        begin
            header_byte = 8'h00;
            if (idx < 8'd4) begin
                case (idx[1:0])
                    2'd0: header_byte = 8'h53; // 'S'
                    2'd1: header_byte = 8'h44; // 'D'
                    2'd2: header_byte = 8'h53; // 'S'
                    2'd3: header_byte = 8'h53; // 'S'
                endcase
            end else if (idx < 8'd8) begin
                header_byte = (idx == 8'd4) ? 8'h01 : 8'h00; // LE version 1
            end else if (idx < 8'd34) begin
                header_byte = cap_cpu_reg[(idx - 8'd8) * 8 +: 8];
            end else if (idx == 8'd34) begin
                header_byte = {4'd0, cap_cpu_reg[211:208]};
            end else if (idx == 8'd36) begin
                header_byte = cap_7ffd;
            end else if (idx == 8'd37) begin
                header_byte = cap_1ffd;
            end else if (idx == 8'd38) begin
                header_byte = cap_eff7;
            end else if (idx == 8'd39) begin
                header_byte = {5'd0, cap_p128k};
            end else if (idx == 8'd40) begin
                header_byte = {5'd0, cap_border};
            end else if (idx == 8'd41) begin
                header_byte = {4'd0, cap_misc};
            end else if (idx == 8'd42) begin
                header_byte = {3'd0, cap_arch};
            end else if (idx == 8'd43) begin
                header_byte = {7'd0, cap_ay_sel_cur};
            end else if (idx >= 8'd44 && idx < 8'd60) begin
                header_byte = cap_ay0_regs[idx[3:0] - 4'd12];
            end else if (idx == 8'd60) begin
                header_byte = {4'd0, cap_ay0_sel};
            end else if (idx == 8'd61) begin
                header_byte = {4'd0, cap_ay1_sel};
            end else if (idx >= 8'd64 && idx < 8'd80) begin
                header_byte = cap_ay1_regs[idx[3:0]];
            end
        end
    endfunction

    typedef enum logic [4:0] {
        ST_IDLE          = 5'd0,
        ST_WAIT_PAUSE    = 5'd1,
        ST_CAP_HDR_WR    = 5'd2,
        ST_CAP_HDR_W1    = 5'd3,
        ST_CAP_HDR_W2    = 5'd4,
        ST_CAP_RAM_RD    = 5'd5,
        ST_CAP_RAM_R1    = 5'd6,
        ST_CAP_RAM_R2    = 5'd7,
        ST_CAP_RAM_WR    = 5'd8,
        ST_CAP_RAM_W1    = 5'd9,
        ST_CAP_RAM_W2    = 5'd10,
        ST_RD_FILL_START = 5'd11,
        ST_RD_FILL_RD    = 5'd12,
        ST_RD_FILL_R1    = 5'd13,
        ST_RD_FILL_R2    = 5'd14,
        ST_WR_DRAIN      = 5'd15,
        ST_WR_DRAIN_W1   = 5'd16,
        ST_WR_DRAIN_W2   = 5'd17,
        ST_RST_HDR_RD    = 5'd18,
        ST_RST_HDR_R1    = 5'd19,
        ST_RST_HDR_R2    = 5'd20,
        ST_RST_RAM_RD    = 5'd21,
        ST_RST_RAM_R1    = 5'd22,
        ST_RST_RAM_R2    = 5'd23,
        ST_RST_RAM_WR    = 5'd24,
        ST_RST_RAM_W1    = 5'd25,
        ST_RST_RAM_W2    = 5'd26,
        ST_RST_AY_WAIT   = 5'd27,
        ST_RST_AY_PULSE  = 5'd28
    } ss_state_t;

    ss_state_t state = ST_IDLE;
    reg [1:0]  pend_kind       = 2'd0; // 0=none, 1=cap, 2=rst, 3=cache_fill
    reg        pend_from_ext   = 1'b0;
    reg        start_seen_sys  = 1'b0;
    reg        load_seen_sys   = 1'b0;
    reg        ext_cap_prev    = 1'b0;
    reg        ext_rst_prev    = 1'b0;
    reg        cap_pend        = 1'b0;
    reg        rst_pend        = 1'b0;

    reg [16:0] byte_cnt        = 17'd0;
    reg [7:0]  rd_byte_hold    = 8'd0;
    reg [31:0] hdr_magic_tmp   = 32'd0;
    reg [31:0] hdr_ver_tmp     = 32'd0;
    reg [47:0] wr_cur          = 48'd0;
    reg [1:0]  wr_byte_lane    = 2'd0;
    reg [8:0]  fill_target_tag = 9'd0;
    reg [6:0]  fill_word_cnt   = 7'd0;
    reg [1:0]  fill_byte_lane  = 2'd0;
    reg [31:0] fill_word_accum = 32'd0;
    reg        fill_two_blocks = 1'b0;

    // AY restore micro-sequencer (chip 1 [0..31 + sel] then chip 0 [0..31 + sel] + select)
    reg [6:0]  ay_step         = 7'd0;
    reg [5:0]  ay_wait         = 6'd0;

    wire any_op_active = (state != ST_IDLE);
    assign ext_busy     = any_op_active || cap_pend || rst_pend;
    assign ss_pause_req = any_op_active || wr_sys_valid || rd_sys_valid || cap_pend || rst_pend;
    assign ss_bus_active = (state != ST_IDLE) && (state != ST_WAIT_PAUSE) &&
                           (state != ST_RST_AY_WAIT) && (state != ST_RST_AY_PULSE) &&
                           pause_z80 && !rom_load && !snap_reset && !tape_req;

    wire sdram_free_sys = pause_z80 && !rom_load && !snap_reset && !tape_req && ram_ready;

    always @(posedge clk_sys) begin
        ss_ram_rd     <= 1'b0;
        ss_ram_we     <= 1'b0;
        ss_reg_set    <= 1'b0;
        ss_hwset      <= 1'b0;
        wr_sys_consume <= 1'b0;
        rd_sys_consume <= 1'b0;
        rd_cache_b_wr <= 1'b0;

        if (reset_sys) begin
            ext_ok         <= 1'b0;
            ext_err        <= 1'b0;
            ay_select_s    <= 1'b1;
            ay0_sel_s      <= 4'd0;
            ay1_sel_s      <= 4'd0;
            old_psg_we     <= 1'b0;
            state          <= ST_IDLE;
            pend_kind      <= 2'd0;
            pend_from_ext  <= 1'b0;
            start_seen_sys <= start_req_tgl_sys;
            load_seen_sys  <= load_req_tgl_sys;
            ext_cap_prev   <= 1'b0;
            ext_rst_prev   <= 1'b0;
            cap_pend       <= 1'b0;
            rst_pend       <= 1'b0;
            ss_ay_active   <= 1'b0;
            ss_ay_wr       <= 1'b0;
            ss_ay_bc       <= 1'b0;
            ss_ay_data     <= 8'd0;
            rd_ack_tgl_sys <= 1'b0;
            wr_drain_idle_sys <= 1'b1;
        end else begin
            // 1. Snoop AY register writes cleanly on clk_sys (matching turbosound.sv)
            old_psg_we <= psg_we;
            if (psg_we && !old_psg_we) begin
                if (psg_bc && (&cpu_dout[7:3])) begin
                    ay_select_s <= cpu_dout[0];
                end else if (psg_bc) begin
                    if (ay_select_s) ay0_sel_s <= cpu_dout[3:0];
                    else             ay1_sel_s <= cpu_dout[3:0];
                end else begin
                    if (ay_select_s) ay0_regs_s[ay0_sel_s] <= cpu_dout;
                    else             ay1_regs_s[ay1_sel_s] <= cpu_dout;
                end
            end

            // Track incoming capture / restore requests safely
            if (start_req_tgl_sys != start_seen_sys) begin
                start_seen_sys <= start_req_tgl_sys;
                cap_pend       <= 1'b1;
                pend_from_ext  <= 1'b0;
            end else if (ext_capture_req && !ext_cap_prev && !cap_pend && !rst_pend) begin
                cap_pend       <= 1'b1;
                pend_from_ext  <= 1'b1;
                ext_ok         <= 1'b0;
                ext_err        <= 1'b0;
            end
            if (load_req_tgl_sys != load_seen_sys) begin
                load_seen_sys  <= load_req_tgl_sys;
                rst_pend       <= 1'b1;
                pend_from_ext  <= 1'b0;
            end else if (ext_restore_req && !ext_rst_prev && !cap_pend && !rst_pend) begin
                rst_pend       <= 1'b1;
                pend_from_ext  <= 1'b1;
                ext_ok         <= 1'b0;
                ext_err        <= 1'b0;
            end
            ext_cap_prev <= ext_capture_req;
            ext_rst_prev <= ext_restore_req;

            case (state)
                ST_IDLE: begin
                    ss_ay_active <= 1'b0;
                    ss_ay_wr     <= 1'b0;
                    wr_drain_idle_sys <= !wr_sys_valid && wr_empty_sys;
                    // Highest priority: drain any pending bridge_wr words before restore/capture
                    if (wr_sys_valid) begin
                        wr_cur       <= wr_sys_payload;
                        wr_byte_lane <= 2'd0;
                        pend_kind    <= 2'd0;
                        state        <= ST_WAIT_PAUSE;
                    end else if (rst_pend && wr_empty_sys) begin
                        pend_kind <= 2'd2;
                        rst_pend  <= 1'b0;
                        state     <= ST_WAIT_PAUSE;
                    end else if (cap_pend && wr_empty_sys) begin
                        pend_kind <= 2'd1;
                        cap_pend  <= 1'b0;
                        state     <= ST_WAIT_PAUSE;
                    end else if (rd_sys_valid) begin
                        fill_target_tag <= rd_sys_tag;
                        fill_two_blocks <= 1'b0;
                        pend_kind       <= 2'd3;
                        state           <= ST_WAIT_PAUSE;
                    end
                end

                ST_WAIT_PAUSE: begin
                    if (sdram_free_sys) begin
                        if (pend_kind == 2'd0) begin
                            // Bridge write 4-byte unpack
                            state <= ST_WR_DRAIN;
                        end else if (pend_kind == 2'd1) begin
                            // Freeze all guest state at clean M1 pause boundary
                            cap_cpu_reg    <= cpu_reg;
                            cap_7ffd       <= page_reg;
                            cap_1ffd       <= page_reg_plus3;
                            cap_eff7       <= page_reg_p1024;
                            cap_p128k      <= page_128k;
                            cap_border     <= border_color;
                            cap_misc       <= {page_scr_copy, shadow_rom, ear_out, mic_out};
                            cap_arch       <= status_arch;
                            cap_ay_sel_cur <= ay_select_s;
                            cap_ay0_sel    <= ay0_sel_s;
                            cap_ay1_sel    <= ay1_sel_s;
                            for (ay_i = 0; ay_i < 16; ay_i = ay_i + 1) begin
                                cap_ay0_regs[ay_i] <= ay0_regs_s[ay_i];
                                cap_ay1_regs[ay_i] <= ay1_regs_s[ay_i];
                            end
                            byte_cnt <= 17'd0;
                            state    <= ST_CAP_HDR_WR;
                        end else if (pend_kind == 2'd2) begin
                            byte_cnt <= 17'd0;
                            state    <= ST_RST_HDR_RD;
                        end else begin
                            state <= ST_RD_FILL_START;
                        end
                    end
                end

                // ---- Drain 1 bridge_wr word (4 bytes, big-endian) ----
                ST_WR_DRAIN: begin
                    ss_ram_addr <= SDRAM_BASE + {7'd0, wr_cur[47:32], wr_byte_lane};
                    case (wr_byte_lane)
                        2'd0: ss_ram_din <= wr_cur[31:24];
                        2'd1: ss_ram_din <= wr_cur[23:16];
                        2'd2: ss_ram_din <= wr_cur[15:8];
                        2'd3: ss_ram_din <= wr_cur[7:0];
                    endcase
                    ss_ram_we <= 1'b1;
                    state     <= ST_WR_DRAIN_W1;
                end
                ST_WR_DRAIN_W1: state <= ST_WR_DRAIN_W2;
                ST_WR_DRAIN_W2: begin
                    if (ram_ready) begin
                        if (wr_byte_lane == 2'd3) begin
                            wr_sys_consume <= 1'b1;
                            state          <= ST_IDLE;
                        end else begin
                            wr_byte_lane <= wr_byte_lane + 2'd1;
                            state        <= ST_WR_DRAIN;
                        end
                    end
                end

                // ---- Capture Header [0..255] ----
                ST_CAP_HDR_WR: begin
                    ss_ram_addr <= SDRAM_BASE + {8'd0, byte_cnt};
                    ss_ram_din  <= header_byte(byte_cnt[7:0]);
                    ss_ram_we   <= 1'b1;
                    state       <= ST_CAP_HDR_W1;
                end
                ST_CAP_HDR_W1: state <= ST_CAP_HDR_W2;
                ST_CAP_HDR_W2: begin
                    if (ram_ready) begin
                        if (byte_cnt[7:0] == 8'hFF) begin
                            byte_cnt <= 17'd0;
                            state    <= ST_CAP_RAM_RD;
                        end else begin
                            byte_cnt <= byte_cnt + 17'd1;
                            state    <= ST_CAP_HDR_WR;
                        end
                    end
                end

                // ---- Capture 128K RAM [0..131071] -> SDRAM_BASE + 0x100 ----
                ST_CAP_RAM_RD: begin
                    ss_ram_addr <= {8'd0, byte_cnt};
                    ss_ram_rd   <= 1'b1;
                    state       <= ST_CAP_RAM_R1;
                end
                ST_CAP_RAM_R1: state <= ST_CAP_RAM_R2;
                ST_CAP_RAM_R2: begin
                    if (ram_ready) begin
                        rd_byte_hold <= ram_dout;
                        state        <= ST_CAP_RAM_WR;
                    end
                end
                ST_CAP_RAM_WR: begin
                    ss_ram_addr <= SDRAM_BASE + 25'h100 + {8'd0, byte_cnt};
                    ss_ram_din  <= rd_byte_hold;
                    ss_ram_we   <= 1'b1;
                    state       <= ST_CAP_RAM_W1;
                end
                ST_CAP_RAM_W1: state <= ST_CAP_RAM_W2;
                ST_CAP_RAM_W2: begin
                    if (ram_ready) begin
                        if (byte_cnt == 17'h1FFFF) begin
                            // Preload read-cache blocks 0 and 1 before flagging OK
                            fill_target_tag <= 9'd0;
                            fill_two_blocks <= 1'b1;
                            state           <= ST_RD_FILL_START;
                        end else begin
                            byte_cnt <= byte_cnt + 17'd1;
                            state    <= ST_CAP_RAM_RD;
                        end
                    end
                end

                // ---- Read-cache block fill (128 words = 512 bytes) ----
                ST_RD_FILL_START: begin
                    fill_word_cnt   <= 7'd0;
                    fill_byte_lane  <= 2'd0;
                    fill_word_accum <= 32'd0;
                    state           <= ST_RD_FILL_RD;
                end
                ST_RD_FILL_RD: begin
                    ss_ram_addr <= SDRAM_BASE + {7'd0, fill_target_tag, fill_word_cnt, fill_byte_lane};
                    ss_ram_rd   <= 1'b1;
                    state       <= ST_RD_FILL_R1;
                end
                ST_RD_FILL_R1: state <= ST_RD_FILL_R2;
                ST_RD_FILL_R2: begin
                    if (ram_ready) begin
                        case (fill_byte_lane)
                            2'd0: fill_word_accum[31:24] <= ram_dout;
                            2'd1: fill_word_accum[23:16] <= ram_dout;
                            2'd2: fill_word_accum[15:8]  <= ram_dout;
                            2'd3: begin
                                rd_cache_b_addr <= {fill_target_tag[0], fill_word_cnt};
                                rd_cache_b_din  <= {fill_word_accum[31:8], ram_dout};
                                rd_cache_b_wr   <= 1'b1;
                            end
                        endcase
                        if (fill_byte_lane == 2'd3) begin
                            if ({fill_target_tag, fill_word_cnt} == (SS_MAX_WORDS - 16'd1) ||
                                fill_word_cnt == 7'd127) begin
                                if (fill_two_blocks && fill_target_tag == 9'd0) begin
                                    fill_target_tag <= 9'd1;
                                    state           <= ST_RD_FILL_START;
                                end else if (fill_two_blocks) begin
                                    fill_two_blocks <= 1'b0;
                                    if (pend_from_ext) ext_ok <= 1'b1;
                                    else begin
                                        done_err_sys <= 1'b0;
                                        done_tgl_sys <= ~done_tgl_sys;
                                    end
                                    state <= ST_IDLE;
                                end else begin
                                    rd_sys_consume <= 1'b1;
                                    rd_ack_tag_sys <= fill_target_tag;
                                    rd_ack_tgl_sys <= ~rd_ack_tgl_sys;
                                    state          <= ST_IDLE;
                                end
                            end else begin
                                fill_word_cnt  <= fill_word_cnt + 7'd1;
                                fill_byte_lane <= 2'd0;
                                state          <= ST_RD_FILL_RD;
                            end
                        end else begin
                            fill_byte_lane <= fill_byte_lane + 2'd1;
                            state          <= ST_RD_FILL_RD;
                        end
                    end
                end

                // ---- Restore Header Read + Validation [0..79] ----
                ST_RST_HDR_RD: begin
                    ss_ram_addr <= SDRAM_BASE + {8'd0, byte_cnt};
                    ss_ram_rd   <= 1'b1;
                    state       <= ST_RST_HDR_R1;
                end
                ST_RST_HDR_R1: state <= ST_RST_HDR_R2;
                ST_RST_HDR_R2: begin
                    if (ram_ready) begin
                        if (byte_cnt < 17'd4) begin
                            case (byte_cnt[1:0])
                                2'd0: hdr_magic_tmp[31:24] <= ram_dout;
                                2'd1: hdr_magic_tmp[23:16] <= ram_dout;
                                2'd2: hdr_magic_tmp[15:8]  <= ram_dout;
                                2'd3: hdr_magic_tmp[7:0]   <= ram_dout;
                            endcase
                        end else if (byte_cnt < 17'd8) begin
                            case (byte_cnt[1:0])
                                2'd0: hdr_ver_tmp[31:24] <= ram_dout;
                                2'd1: hdr_ver_tmp[23:16] <= ram_dout;
                                2'd2: hdr_ver_tmp[15:8]  <= ram_dout;
                                2'd3: hdr_ver_tmp[7:0]   <= ram_dout;
                            endcase
                            if (byte_cnt == 17'd7) begin
                                if (hdr_magic_tmp != SS_MAGIC_BE ||
                                    {hdr_ver_tmp[31:8], ram_dout} != SS_VERSION_LE) begin
                                    if (pend_from_ext) ext_err <= 1'b1;
                                    else begin
                                        done_err_sys <= 1'b1;
                                        done_tgl_sys <= ~done_tgl_sys;
                                    end
                                    state <= ST_IDLE;
                                end else begin
                                    byte_cnt <= byte_cnt + 17'd1;
                                    state    <= ST_RST_HDR_RD;
                                end
                            end
                        end else begin
                            if (byte_cnt >= 17'd8 && byte_cnt < 17'd34) begin
                                ss_reg[(byte_cnt[7:0] - 8'd8) * 8 +: 8] <= ram_dout;
                            end else if (byte_cnt == 17'd34) begin
                                ss_reg[211:208] <= ram_dout[3:0];
                            end else if (byte_cnt == 17'd36) ss_7ffd       <= ram_dout;
                            else if (byte_cnt == 17'd37) ss_1ffd       <= ram_dout;
                            else if (byte_cnt == 17'd38) ss_eff7       <= ram_dout;
                            else if (byte_cnt == 17'd39) ss_p128k      <= ram_dout[2:0];
                            else if (byte_cnt == 17'd40) ss_border     <= ram_dout[2:0];
                            else if (byte_cnt == 17'd41) begin
                                ss_scr_copy   <= ram_dout[3];
                                ss_shadow_rom <= ram_dout[2];
                                ss_ear_out    <= ram_dout[1];
                                ss_mic_out    <= ram_dout[0];
                            end else if (byte_cnt == 17'd42) ss_hw <= ram_dout[4:0];
                            else if (byte_cnt == 17'd43) rst_ay_select_s <= ram_dout[0];
                            else if (byte_cnt >= 17'd44 && byte_cnt < 17'd60) begin
                                rst_ay0_regs[byte_cnt[3:0] - 4'd12] <= ram_dout;
                            end else if (byte_cnt == 17'd60) rst_ay0_sel_s <= ram_dout[3:0];
                            else if (byte_cnt == 17'd61) rst_ay1_sel_s <= ram_dout[3:0];
                            else if (byte_cnt >= 17'd64 && byte_cnt < 17'd80) begin
                                rst_ay1_regs[byte_cnt[3:0]] <= ram_dout;
                            end
                        end

                        if (!(byte_cnt == 17'd7)) begin
                            if (byte_cnt == 17'd79) begin
                                byte_cnt <= 17'd0;
                                state    <= ST_RST_RAM_RD;
                            end else begin
                                byte_cnt <= byte_cnt + 17'd1;
                                state    <= ST_RST_HDR_RD;
                            end
                        end
                    end
                end

                // ---- Restore 128K RAM SDRAM_BASE + 0x100 -> 0x000000..0x01FFFF ----
                ST_RST_RAM_RD: begin
                    ss_ram_addr <= SDRAM_BASE + 25'h100 + {8'd0, byte_cnt};
                    ss_ram_rd   <= 1'b1;
                    state       <= ST_RST_RAM_R1;
                end
                ST_RST_RAM_R1: state <= ST_RST_RAM_R2;
                ST_RST_RAM_R2: begin
                    if (ram_ready) begin
                        rd_byte_hold <= ram_dout;
                        state        <= ST_RST_RAM_WR;
                    end
                end
                ST_RST_RAM_WR: begin
                    ss_ram_addr <= {8'd0, byte_cnt};
                    ss_ram_din  <= rd_byte_hold;
                    ss_ram_we   <= 1'b1;
                    state       <= ST_RST_RAM_W1;
                end
                ST_RST_RAM_W1: state <= ST_RST_RAM_W2;
                ST_RST_RAM_W2: begin
                    if (ram_ready) begin
                        if (byte_cnt == 17'h1FFFF) begin
                            // Pulse ss_reg_set (and ss_hwset if arch changed) + sync shadow state
                            ss_reg_set  <= 1'b1;
                            if (ss_hw != status_arch) ss_hwset <= 1'b1;
                            ay_select_s <= rst_ay_select_s;
                            ay0_sel_s   <= rst_ay0_sel_s;
                            ay1_sel_s   <= rst_ay1_sel_s;
                            for (ay_i = 0; ay_i < 16; ay_i = ay_i + 1) begin
                                ay0_regs_s[ay_i] <= rst_ay0_regs[ay_i];
                                ay1_regs_s[ay_i] <= rst_ay1_regs[ay_i];
                            end
                            ss_ay_active <= 1'b1;
                            ay_step      <= 7'd0;
                            ay_wait      <= 6'd16;
                            state        <= ST_RST_AY_WAIT;
                        end else begin
                            byte_cnt <= byte_cnt + 17'd1;
                            state    <= ST_RST_RAM_RD;
                        end
                    end
                end

                // ---- Replay AY chip 1 [0..31+addr] + chip 0 [0..31+addr] + ay_select ----
                // Step 0: select chip 1 (0xFE); 1..32: chip 1 R0..R15 pairs; 33: chip 1 addr;
                // Step 34: select chip 0 (0xFF); 35..66: chip 0 R0..R15 pairs; 67: chip 0 addr;
                // Step 68: final ay_select byte {5'b11111, 2'b00, rst_ay_select_s}.
                ST_RST_AY_WAIT: begin
                    ss_ay_wr <= 1'b0;
                    if (ay_wait != 6'd0) begin
                        ay_wait <= ay_wait - 6'd1;
                    end else begin
                        if (ay_step == 7'd0) begin
                            ss_ay_bc   <= 1'b1;
                            ss_ay_data <= 8'hFE;
                        end else if (ay_step <= 7'd32) begin
                            reg [4:0] idx1;
                            idx1 = ay_step[4:0] - 5'd1;
                            ss_ay_bc   <= ~idx1[0];
                            ss_ay_data <= idx1[0] ? rst_ay1_regs[idx1[4:1]] : {4'd0, idx1[4:1]};
                        end else if (ay_step == 7'd33) begin
                            ss_ay_bc   <= 1'b1;
                            ss_ay_data <= {4'd0, rst_ay1_sel_s};
                        end else if (ay_step == 7'd34) begin
                            ss_ay_bc   <= 1'b1;
                            ss_ay_data <= 8'hFF;
                        end else if (ay_step <= 7'd66) begin
                            reg [5:0] idx0;
                            idx0 = ay_step[5:0] - 6'd35;
                            ss_ay_bc   <= ~idx0[0];
                            ss_ay_data <= idx0[0] ? rst_ay0_regs[idx0[4:1]] : {4'd0, idx0[4:1]};
                        end else if (ay_step == 7'd67) begin
                            ss_ay_bc   <= 1'b1;
                            ss_ay_data <= {4'd0, rst_ay0_sel_s};
                        end else begin
                            ss_ay_bc   <= 1'b1;
                            ss_ay_data <= {7'b1111111, rst_ay_select_s};
                        end
                        ss_ay_wr <= 1'b1;
                        ay_wait  <= 6'd16;
                        state    <= ST_RST_AY_PULSE;
                    end
                end
                ST_RST_AY_PULSE: begin
                    if (ay_wait != 6'd0) begin
                        ay_wait <= ay_wait - 6'd1;
                    end else begin
                        ss_ay_wr <= 1'b0;
                        ay_wait  <= 6'd16;
                        if (ay_step == 7'd68) begin
                            ss_ay_active <= 1'b0;
                            if (pend_from_ext) ext_ok <= 1'b1;
                            else begin
                                done_err_sys <= 1'b0;
                                done_tgl_sys <= ~done_tgl_sys;
                            end
                            state <= ST_IDLE;
                        end else begin
                            ay_step <= ay_step + 7'd1;
                            state   <= ST_RST_AY_WAIT;
                        end
                    end
                end

                default: state <= ST_IDLE;
            endcase
        end
    end

`ifdef FORMAL
    always @(posedge clk_74a) begin
        if (pll_locked_74a) assert(wr_fifo_count <= 7'd64);
    end

    // Held-payload stability across clk_sys -> clk_74a capture (done_err_sys & rd_ack_tag_sys)
    reg       cap_done_tgl_prev = 1'b0;
    reg       cap_done_err_prev = 1'b0;
    reg       cap_rd_ack_prev   = 1'b0;
    reg [8:0] cap_rd_tag_prev   = 9'd0;

    always @(posedge clk_sys) begin
        if (reset_sys) begin
            cap_done_tgl_prev <= done_tgl_sys;
            cap_done_err_prev <= done_err_sys;
            cap_rd_ack_prev   <= rd_ack_tgl_sys;
            cap_rd_tag_prev   <= rd_ack_tag_sys;
        end else begin
            if (done_tgl_sys != done_ack_tgl_74 && done_tgl_sys == cap_done_tgl_prev) begin
                assert(done_err_sys == cap_done_err_prev);
            end
            if (rd_ack_tgl_sys != rd_ack_seen_74 && rd_ack_tgl_sys == cap_rd_ack_prev) begin
                assert(rd_ack_tag_sys == cap_rd_tag_prev);
            end
            cap_done_tgl_prev <= done_tgl_sys;
            cap_done_err_prev <= done_err_sys;
            cap_rd_ack_prev   <= rd_ack_tgl_sys;
            cap_rd_tag_prev   <= rd_ack_tag_sys;
        end
    end
`endif

endmodule
