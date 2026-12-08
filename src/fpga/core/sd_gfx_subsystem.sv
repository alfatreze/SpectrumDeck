// SPDX-License-Identifier: MIT
// Top-level SpectrumDeck 256 KB Async SRAM Graphics Subsystem (0x7000_0000 MMIO).
// Integrates MMIO register file, 2 KB command ring M10K, double-buffered palette M10K,
// draw engine, dual-line scanout, compositor, and async SRAM arbiter.
module sd_gfx_subsystem (
    input  wire        clk_pico,
    input  wire        pico_reset_n,
    input  wire        clk_56,
    input  wire        gfx_56_reset_n,

    // PicoRV32 MMIO bus (0x7000_0000 window)
    input  wire        selected,
    input  wire [31:0] addr,
    input  wire [31:0] wdata,
    input  wire [3:0]  wstrb,
    output reg         ready,
    output reg  [31:0] rdata,

    // Video window & guest input (clk_56 domain)
    input  wire        de,
    input  wire        vbl,
    input  wire        ce_pix_7m,
    input  wire        scale_2x,
    input  wire [23:0] guest_rgb,
    output wire [23:0] comp_rgb,
    output wire [1:0]  committed_mode,

    // Physical 256 KB async SRAM pins (split tri-state)
    output wire [16:0] sram_a,
    output wire [15:0] sram_dq_out,
    output wire        sram_dq_oe,
    input  wire [15:0] sram_dq_in,
    output wire        sram_oe_n,
    output wire        sram_we_n,
    output wire        sram_ub_n,
    output wire        sram_lb_n
);
    localparam [31:0] SIGNATURE = 32'h5344_4731; // "SDG1"
    localparam [31:0] VERSION   = 32'h0001_0000; // 1.0

    localparam [7:0] ERR_NONE  = 8'h00;
    localparam [7:0] ERR_FAULT = 8'h05;
    localparam [7:0] ERR_RANGE = 8'h06;
    localparam [7:0] ERR_MODE  = 8'h07;

    wire addr_win = (addr[31:28] == 4'h7);
    wire is_regs  = addr_win && (addr[27:8]  == 20'd0);    // 0x7000_0000..0x7000_00FF
    wire is_ring  = addr_win && (addr[27:11] == 17'h0002); // 0x7000_1000..0x7000_17FF (2 KB = 512 x 32b)
    wire is_pal   = addr_win && (addr[27:10] == 18'h0008); // 0x7000_2000..0x7000_23FF (256 x 32b)

    // Cross-domain registers (clk_pico owned -> toggle-captured in clk_56)
    reg [5:0]  reg_producer_idx;
    reg [31:0] reg_present_req_gen;
    reg [1:0]  reg_req_mode;
    reg [17:0] reg_sram_addr;
    reg [7:0]  cpu_err_latch;

    reg        prod_toggle, gen_toggle, mode_toggle, err_clr_toggle;

    // CPU-to-SRAM mailbox (clk_pico -> clk_56 -> clk_pico)
    reg        sram_wait;
    reg        cpu_op_toggle;
    reg        cpu_sram_we;
    reg        cpu_sram_is8;
    reg        cpu_sram_odd;
    reg [1:0]  cpu_sram_be;
    reg [16:0] cpu_sram_addr;
    reg [15:0] cpu_sram_wdata;
    reg        cpu_done_sync1, cpu_done_sync2;

    // Status mirrors from clk_56 -> clk_pico
    reg [5:0]  pico_consumer_idx;
    reg [31:0] pico_completed_gen;
    reg [31:0] pico_underflow_count;
    reg [31:0] pico_frame_counter;
    reg [1:0]  pico_committed_mode;
    reg [1:0]  pico_line_ready;
    reg        pico_front_buf_sel;
    reg        pico_front_pal_sel;
    reg        pico_engine_busy;
    reg        pico_engine_err;
    reg [7:0]  pico_engine_errc;
    reg        pico_front_write_fault;
    reg        pico_vbl;
    reg        pico_de;

    // Ring M10K (512 x 32b): Port A = clk_pico, Port B = clk_56 draw engine
    wire        ring_a_wr = selected && !ready && !sram_wait && is_ring && (wstrb != 4'd0);
    wire [31:0] ring_a_dout;
    wire [8:0]  ring_b_addr;
    wire [31:0] ring_b_dout;

    bram_block_dp #(.DATA(32), .ADDR(9)) u_cmd_ring (
        .a_clk  (clk_pico),
        .a_wr   (ring_a_wr),
        .a_addr (addr[10:2]),
        .a_din  (wdata),
        .a_dout (ring_a_dout),

        .b_clk  (clk_56),
        .b_wr   (1'b0),
        .b_addr (ring_b_addr),
        .b_din  (32'd0),
        .b_dout (ring_b_dout)
    );

    // Palette write strobe (to inactive bank in sd_compositor)
    wire pal_we = selected && !ready && !sram_wait && is_pal && (wstrb != 4'd0);

    // ---- clk_56 engine + scanout + compositor + SRAM controller ----
    reg        prod_s1, prod_s2, prod_seen;
    reg        gen_s1,  gen_s2,  gen_seen;
    reg        mode_s1, mode_s2, mode_seen;
    reg        eclr_s1, eclr_s2, eclr_seen;
    reg [5:0]  engine_producer_idx;
    reg [31:0] engine_present_req_gen;
    reg [1:0]  engine_req_mode;
    wire       engine_err_clear = (eclr_s2 != eclr_seen);

    reg        cpu_op_s1, cpu_op_s2, cpu_op_seen;
    reg        cpu_req_56;
    reg        cpu_done_toggle;
    reg [15:0] cpu_rdata_hold;
    reg        cpu_fault_hold;

    wire        front_buf_sel, front_pal_sel, front_write_fault;
    wire [5:0]  consumer_idx;
    wire [31:0] completed_gen, frame_counter, underflow_count;
    wire        engine_busy, engine_err;
    wire [7:0]  engine_error_code;
    wire [1:0]  line_ready;
    wire        vblank_start_pulse;

    wire        scan_req, scan_ack;
    wire [16:0] scan_addr;
    wire [15:0] scan_rdata;

    wire        draw_req, draw_we, draw_ack, draw_fault;
    wire [1:0]  draw_be;
    wire [16:0] draw_addr;
    wire [15:0] draw_wdata, draw_rdata;

    wire        cpu_ack, cpu_fault;
    wire [15:0] cpu_rdata;

    always @(posedge clk_56 or negedge gfx_56_reset_n) begin
        if (!gfx_56_reset_n) begin
            prod_s1 <= 1'b0; prod_s2 <= 1'b0; prod_seen <= 1'b0; engine_producer_idx    <= 6'd0;
            gen_s1  <= 1'b0; gen_s2  <= 1'b0; gen_seen  <= 1'b0; engine_present_req_gen <= 32'd0;
            mode_s1 <= 1'b0; mode_s2 <= 1'b0; mode_seen <= 1'b0; engine_req_mode        <= 2'd0;
            eclr_s1 <= 1'b0; eclr_s2 <= 1'b0; eclr_seen <= 1'b0;
            cpu_op_s1 <= 1'b0; cpu_op_s2 <= 1'b0; cpu_op_seen <= 1'b0;
            cpu_req_56 <= 1'b0; cpu_done_toggle <= 1'b0;
            cpu_rdata_hold <= 16'd0; cpu_fault_hold <= 1'b0;
        end else begin
            prod_s1 <= prod_toggle;    prod_s2 <= prod_s1;
            gen_s1  <= gen_toggle;     gen_s2  <= gen_s1;
            mode_s1 <= mode_toggle;    mode_s2 <= mode_s1;
            eclr_s1 <= err_clr_toggle; eclr_s2 <= eclr_s1;
            eclr_seen <= eclr_s2;

            if (prod_s2 != prod_seen) begin
                prod_seen           <= prod_s2;
                engine_producer_idx <= reg_producer_idx;
            end
            if (gen_s2 != gen_seen) begin
                gen_seen               <= gen_s2;
                engine_present_req_gen <= reg_present_req_gen;
            end
            if (mode_s2 != mode_seen) begin
                mode_seen       <= mode_s2;
                engine_req_mode <= reg_req_mode;
            end

            cpu_op_s1 <= cpu_op_toggle;
            cpu_op_s2 <= cpu_op_s1;
            if (!cpu_req_56 && (cpu_op_s2 != cpu_op_seen)) begin
                cpu_op_seen <= cpu_op_s2;
                cpu_req_56  <= 1'b1;
            end else if (cpu_ack) begin
                cpu_req_56      <= 1'b0;
                cpu_rdata_hold  <= cpu_rdata;
                cpu_fault_hold  <= cpu_fault;
                cpu_done_toggle <= cpu_op_seen;
            end
        end
    end

    sd_sram_ctrl u_sram_ctrl (
        .clk_56            (clk_56),
        .reset_n           (gfx_56_reset_n),
        .front_buf_sel     (front_buf_sel),
        .fault_clear       (engine_err_clear),
        .front_write_fault (front_write_fault),

        .scan_req          (scan_req),
        .scan_addr         (scan_addr),
        .scan_ack          (scan_ack),
        .scan_rdata        (scan_rdata),

        .draw_req          (draw_req),
        .draw_we           (draw_we),
        .draw_be           (draw_be),
        .draw_addr         (draw_addr),
        .draw_wdata        (draw_wdata),
        .draw_ack          (draw_ack),
        .draw_rdata        (draw_rdata),
        .draw_fault        (draw_fault),

        .cpu_req           (cpu_req_56),
        .cpu_we            (cpu_sram_we),
        .cpu_be            (cpu_sram_be),
        .cpu_addr          (cpu_sram_addr),
        .cpu_wdata         (cpu_sram_wdata),
        .cpu_ack           (cpu_ack),
        .cpu_rdata         (cpu_rdata),
        .cpu_fault         (cpu_fault),

        .sram_a            (sram_a),
        .sram_dq_out       (sram_dq_out),
        .sram_dq_oe        (sram_dq_oe),
        .sram_dq_in        (sram_dq_in),
        .sram_oe_n         (sram_oe_n),
        .sram_we_n         (sram_we_n),
        .sram_ub_n         (sram_ub_n),
        .sram_lb_n         (sram_lb_n)
    );

    sd_draw_engine u_draw_engine (
        .clk_56          (clk_56),
        .reset_n         (gfx_56_reset_n),
        .producer_idx    (engine_producer_idx),
        .consumer_idx    (consumer_idx),
        .present_req_gen (engine_present_req_gen),
        .completed_gen   (completed_gen),
        .req_mode        (engine_req_mode),
        .committed_mode  (committed_mode),
        .vblank_start    (vblank_start_pulse),
        .frame_counter   (frame_counter),
        .front_buf_sel   (front_buf_sel),
        .front_pal_sel   (front_pal_sel),
        .engine_busy     (engine_busy),
        .engine_err      (engine_err),
        .error_code      (engine_error_code),
        .err_clear       (engine_err_clear),
        .ring_raddr      (ring_b_addr),
        .ring_rdata      (ring_b_dout),
        .sram_req        (draw_req),
        .sram_we         (draw_we),
        .sram_be         (draw_be),
        .sram_addr       (draw_addr),
        .sram_wdata      (draw_wdata),
        .sram_ack        (draw_ack),
        .sram_rdata      (draw_rdata),
        .sram_fault      (draw_fault)
    );

    wire [7:0] scan_pix_idx;
    wire       scan_mask;
    wire       scan_valid;

    sd_scanout u_scanout (
        .clk_56             (clk_56),
        .reset_n            (gfx_56_reset_n),
        .de                 (de),
        .vbl                (vbl),
        .ce_pix_7m          (ce_pix_7m),
        .scale_2x           (scale_2x),
        .front_buf_sel      (front_buf_sel),
        .committed_mode     (committed_mode),
        .sram_req           (scan_req),
        .sram_addr          (scan_addr),
        .sram_ack           (scan_ack),
        .sram_rdata         (scan_rdata),
        .scan_pix_idx       (scan_pix_idx),
        .scan_mask          (scan_mask),
        .scan_valid         (scan_valid),
        .underflow_count    (underflow_count),
        .line_ready         (line_ready),
        .vblank_start_pulse (vblank_start_pulse)
    );

    sd_compositor u_compositor (
        .clk_pico           (clk_pico),
        .pal_we             (pal_we),
        .pal_waddr          (addr[9:2]),
        .pal_wdata          (wdata[23:0]),
        .front_pal_sel_pico (pico_front_pal_sel),
        .clk_56             (clk_56),
        .reset_n            (gfx_56_reset_n),
        .front_pal_sel      (front_pal_sel),
        .committed_mode     (committed_mode),
        .de                 (de),
        .scan_pix_idx       (scan_pix_idx),
        .scan_mask          (scan_mask),
        .scan_valid         (scan_valid),
        .guest_rgb          (guest_rgb),
        .comp_rgb           (comp_rgb)
    );

    // ---- clk_pico MMIO register interface ----
    reg ring_read_wait;

    always @(posedge clk_pico or negedge pico_reset_n) begin
        if (!pico_reset_n) begin
            ready                  <= 1'b0;
            rdata                  <= 32'd0;
            reg_producer_idx       <= 6'd0;
            reg_present_req_gen    <= 32'd0;
            reg_req_mode           <= 2'd0;
            reg_sram_addr          <= 18'd0;
            cpu_err_latch          <= ERR_NONE;
            prod_toggle            <= 1'b0;
            gen_toggle             <= 1'b0;
            mode_toggle            <= 1'b0;
            err_clr_toggle         <= 1'b0;
            sram_wait              <= 1'b0;
            ring_read_wait         <= 1'b0;
            cpu_op_toggle          <= 1'b0;
            cpu_sram_we            <= 1'b0;
            cpu_sram_is8           <= 1'b0;
            cpu_sram_odd           <= 1'b0;
            cpu_sram_be            <= 2'b00;
            cpu_sram_addr          <= 17'd0;
            cpu_sram_wdata         <= 16'd0;
            cpu_done_sync1         <= 1'b0;
            cpu_done_sync2         <= 1'b0;
            pico_consumer_idx      <= 6'd0;
            pico_completed_gen     <= 32'd0;
            pico_underflow_count   <= 32'd0;
            pico_frame_counter     <= 32'd0;
            pico_committed_mode    <= 2'd0;
            pico_line_ready        <= 2'b00;
            pico_front_buf_sel     <= 1'b0;
            pico_front_pal_sel     <= 1'b0;
            pico_engine_busy       <= 1'b0;
            pico_engine_err        <= 1'b0;
            pico_engine_errc       <= ERR_NONE;
            pico_front_write_fault <= 1'b0;
            pico_vbl               <= 1'b0;
            pico_de                <= 1'b0;
        end else begin
            cpu_done_sync1         <= cpu_done_toggle;
            cpu_done_sync2         <= cpu_done_sync1;
            pico_consumer_idx      <= consumer_idx;
            pico_completed_gen     <= completed_gen;
            pico_underflow_count   <= underflow_count;
            pico_frame_counter     <= frame_counter;
            pico_committed_mode    <= committed_mode;
            pico_line_ready        <= line_ready;
            pico_front_buf_sel     <= front_buf_sel;
            pico_front_pal_sel     <= front_pal_sel;
            pico_engine_busy       <= engine_busy;
            pico_engine_err        <= engine_err;
            pico_engine_errc       <= engine_error_code;
            pico_front_write_fault <= front_write_fault;
            pico_vbl               <= vbl;
            pico_de                <= de;

            if (ready) begin
                ready <= 1'b0;
            end else if (sram_wait) begin
                if (cpu_done_sync2 == cpu_op_toggle) begin
                    sram_wait <= 1'b0;
                    ready     <= 1'b1;
                    if (cpu_sram_we) begin
                        rdata <= 32'd0;
                    end else if (cpu_sram_is8) begin
                        rdata <= {24'd0, cpu_sram_odd ? cpu_rdata_hold[15:8] : cpu_rdata_hold[7:0]};
                    end else begin
                        rdata <= {16'd0, cpu_rdata_hold};
                    end
                    reg_sram_addr <= reg_sram_addr + (cpu_sram_is8 ? 18'd1 : 18'd2);
                    if (cpu_fault_hold) begin
                        cpu_err_latch <= ERR_FAULT;
                    end
                end
            end else if (ring_read_wait) begin
                ring_read_wait <= 1'b0;
                ready          <= 1'b1;
                rdata          <= ring_a_dout;
            end else if (selected) begin
                if (is_ring) begin
                    if (wstrb != 4'd0) begin
                        ready <= 1'b1;
                        rdata <= 32'd0;
                    end else begin
                        ring_read_wait <= 1'b1;
                    end
                end else if (is_pal) begin
                    ready <= 1'b1;
                    rdata <= 32'd0;
                end else if (is_regs) begin
                    if (wstrb != 4'd0) begin
                        case (addr[7:0])
                            8'h0C: begin
                                cpu_err_latch  <= ERR_NONE;
                                err_clr_toggle <= ~err_clr_toggle;
                                ready          <= 1'b1;
                            end
                            8'h18: begin
                                reg_producer_idx <= wdata[5:0];
                                prod_toggle      <= ~prod_toggle;
                                ready            <= 1'b1;
                            end
                            8'h20: begin
                                prod_toggle <= ~prod_toggle;
                                ready       <= 1'b1;
                            end
                            8'h24: begin
                                reg_present_req_gen <= wdata;
                                gen_toggle          <= ~gen_toggle;
                                ready               <= 1'b1;
                            end
                            8'h34: begin
                                if (wdata[1:0] == 2'd3) begin
                                    cpu_err_latch <= ERR_MODE;
                                end else begin
                                    reg_req_mode <= wdata[1:0];
                                    mode_toggle  <= ~mode_toggle;
                                end
                                ready <= 1'b1;
                            end
                            8'h40: begin
                                reg_sram_addr <= wdata[17:0];
                                ready         <= 1'b1;
                            end
                            8'h44: begin
                                // 16-bit write strictly inside staging (0x32A00..0x3FFFF) and halfword-aligned
                                if (reg_sram_addr < 18'h32A00 || reg_sram_addr[0]) begin
                                    cpu_err_latch <= ERR_RANGE;
                                    ready         <= 1'b1;
                                end else begin
                                    cpu_sram_we    <= 1'b1;
                                    cpu_sram_is8   <= 1'b0;
                                    cpu_sram_odd   <= 1'b0;
                                    cpu_sram_be    <= 2'b11;
                                    cpu_sram_addr  <= reg_sram_addr[17:1];
                                    cpu_sram_wdata <= wdata[15:0];
                                    cpu_op_toggle  <= ~cpu_op_toggle;
                                    sram_wait      <= 1'b1;
                                end
                            end
                            8'h48: begin
                                // 8-bit write strictly inside staging (0x32A00..0x3FFFF)
                                if (reg_sram_addr < 18'h32A00) begin
                                    cpu_err_latch <= ERR_RANGE;
                                    ready         <= 1'b1;
                                end else begin
                                    cpu_sram_we    <= 1'b1;
                                    cpu_sram_is8   <= 1'b1;
                                    cpu_sram_odd   <= reg_sram_addr[0];
                                    cpu_sram_be    <= reg_sram_addr[0] ? 2'b10 : 2'b01;
                                    cpu_sram_addr  <= reg_sram_addr[17:1];
                                    cpu_sram_wdata <= {wdata[7:0], wdata[7:0]};
                                    cpu_op_toggle  <= ~cpu_op_toggle;
                                    sram_wait      <= 1'b1;
                                end
                            end
                            default: begin
                                ready <= 1'b1;
                            end
                        endcase
                        rdata <= 32'd0;
                    end else begin
                        case (addr[7:0])
                            8'h00: begin rdata <= SIGNATURE; ready <= 1'b1; end
                            8'h04: begin rdata <= VERSION;   ready <= 1'b1; end
                            8'h08: begin
                                rdata <= {
                                    24'd0,
                                    pico_front_write_fault,
                                    (pico_engine_err || (cpu_err_latch != ERR_NONE)),
                                    (reg_present_req_gen != pico_completed_gen),
                                    pico_vbl,
                                    pico_front_pal_sel,
                                    pico_front_buf_sel,
                                    (pico_consumer_idx != reg_producer_idx),
                                    pico_engine_busy
                                };
                                ready <= 1'b1;
                            end
                            8'h0C: begin
                                rdata <= {24'd0, (pico_engine_errc != ERR_NONE) ? pico_engine_errc : cpu_err_latch};
                                ready <= 1'b1;
                            end
                            8'h10: begin rdata <= 32'h7000_1000; ready <= 1'b1; end
                            8'h14: begin rdata <= 32'd64;        ready <= 1'b1; end
                            8'h18: begin rdata <= {26'd0, reg_producer_idx};  ready <= 1'b1; end
                            8'h1C: begin rdata <= {26'd0, pico_consumer_idx}; ready <= 1'b1; end
                            8'h24: begin rdata <= reg_present_req_gen;  ready <= 1'b1; end
                            8'h28: begin rdata <= pico_completed_gen;   ready <= 1'b1; end
                            8'h2C: begin rdata <= {30'd0, pico_front_pal_sel, pico_front_buf_sel}; ready <= 1'b1; end
                            8'h30: begin rdata <= pico_underflow_count; ready <= 1'b1; end
                            8'h34: begin rdata <= {30'd0, reg_req_mode};        ready <= 1'b1; end
                            8'h38: begin rdata <= {30'd0, pico_committed_mode}; ready <= 1'b1; end
                            8'h40: begin rdata <= {14'd0, reg_sram_addr};       ready <= 1'b1; end
                            8'h44: begin
                                cpu_sram_we    <= 1'b0;
                                cpu_sram_is8   <= 1'b0;
                                cpu_sram_odd   <= 1'b0;
                                cpu_sram_be    <= 2'b11;
                                cpu_sram_addr  <= reg_sram_addr[17:1];
                                cpu_sram_wdata <= 16'd0;
                                cpu_op_toggle  <= ~cpu_op_toggle;
                                sram_wait      <= 1'b1;
                            end
                            8'h48: begin
                                cpu_sram_we    <= 1'b0;
                                cpu_sram_is8   <= 1'b1;
                                cpu_sram_odd   <= reg_sram_addr[0];
                                cpu_sram_be    <= 2'b11;
                                cpu_sram_addr  <= reg_sram_addr[17:1];
                                cpu_sram_wdata <= 16'd0;
                                cpu_op_toggle  <= ~cpu_op_toggle;
                                sram_wait      <= 1'b1;
                            end
                            8'h4C: begin rdata <= pico_frame_counter; ready <= 1'b1; end
                            8'h50: begin
                                rdata <= {24'd0, pico_line_ready, pico_vbl, pico_de, pico_committed_mode, reg_req_mode};
                                ready <= 1'b1;
                            end
                            default: begin rdata <= 32'd0; ready <= 1'b1; end
                        endcase
                    end
                end else begin
                    ready <= 1'b1;
                    rdata <= 32'd0;
                end
            end
        end
    end
endmodule
