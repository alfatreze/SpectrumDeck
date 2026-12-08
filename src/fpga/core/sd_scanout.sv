// SPDX-License-Identifier: MIT
// Dual-line-buffer M10K scanout prefetch and active-window coordinate tracker on clk_56.
// Derives logical (ui_x, ui_y) solely from (de, vbl, ce_pix_7m), never raw ULA counters.
module sd_scanout (
    input  wire        clk_56,
    input  wire        reset_n,

    // Video window timing signals (clk_56 domain)
    input  wire        de,
    input  wire        vbl,
    input  wire        ce_pix_7m,
    input  wire        scale_2x,
    input  wire        front_buf_sel,
    input  wire [1:0]  committed_mode,

    // SRAM arbiter Client 0 (read-only, highest priority)
    output reg         sram_req,
    output reg  [16:0] sram_addr,
    input  wire        sram_ack,
    input  wire [15:0] sram_rdata,

    // Compositor pixel interface (1 clk_56 cycle after lookup)
    output wire [7:0]  scan_pix_idx,
    output wire        scan_mask,
    output wire        scan_valid,
    output reg  [31:0] underflow_count,
    output reg  [1:0]  line_ready,
    output wire        vblank_start_pulse
);
    // M10K dual-line buffers: 2 buffers x 512 px slots = 1024 B (1 M10K), 2 x 64 mask bytes = 128 B (1 M10K).
    (* ramstyle = "M10K, no_rw_check" *) reg [7:0] pix_line_ram  [0:1023];
    (* ramstyle = "M10K, no_rw_check" *) reg [7:0] mask_line_ram [0:127];

    // Write port registers for M10K simple dual-port inference
    reg        pix_we, mask_we;
    reg [9:0]  pix_waddr;
    reg [7:0]  pix_wdata;
    reg [6:0]  mask_waddr;
    reg [7:0]  mask_wdata;

    always @(posedge clk_56) begin
        if (pix_we) begin
            pix_line_ram[pix_waddr] <= pix_wdata;
        end
    end

    always @(posedge clk_56) begin
        if (mask_we) begin
            mask_line_ram[mask_waddr] <= mask_wdata;
        end
    end

    reg        vbl_d, de_d;
    reg        vblank_start_d1;
    reg        ce_pix_d1;
    reg [8:0]  ui_x;
    reg [8:0]  ui_y;
    reg        sub_x;
    reg        sub_y;
    reg        line_underflow;

    wire vblank_start = vbl && !vbl_d;
    wire de_rise      = de && !de_d;
    wire de_fall      = !de && de_d;
    assign vblank_start_pulse = vblank_start;

    // Read ports: capture M10K word on every clk_56 at current (ui_y[0], ui_x)
    reg [7:0] pix_q_r;
    reg [7:0] mask_q_r;
    reg [2:0] bit_sel_d1;
    reg       valid_d1;

    wire [9:0] pix_raddr  = {ui_y[0], ui_x};
    wire [6:0] mask_raddr = {ui_y[0], ui_x[8:3]};

    always @(posedge clk_56) begin
        pix_q_r  <= pix_line_ram[pix_raddr];
        mask_q_r <= mask_line_ram[mask_raddr];
    end

    assign scan_valid   = valid_d1;
    assign scan_pix_idx = valid_d1 ? pix_q_r : 8'd0;
    assign scan_mask    = valid_d1 ? mask_q_r[bit_sel_d1] : (committed_mode == 2'd1);

    // Prefetch FSM: reads 160 pixel words + 20 mask words per line into target line buffer.
    localparam [2:0] PF_IDLE    = 3'd0;
    localparam [2:0] PF_PIX_RD  = 3'd1;
    localparam [2:0] PF_PIX_HI  = 3'd2;
    localparam [2:0] PF_MASK_RD = 3'd3;
    localparam [2:0] PF_MASK_HI = 3'd4;

    reg [2:0]  pf_state;
    reg        pf_buf;
    reg [7:0]  pf_widx;
    reg [7:0]  pf_hi_byte;
    reg [16:0] pf_pix_base;
    reg [16:0] pf_mask_base;

    wire [16:0] front_pix_word  = front_buf_sel ? 17'h0B400 : 17'h00000;
    wire [16:0] front_mask_word = front_buf_sel ? 17'h17E80 : 17'h16800;
    wire        ui_enabled      = (committed_mode != 2'd0);
    wire [8:0]  active_max_y    = (committed_mode == 2'd1) ? 9'd287 : 9'd239;

    always @(posedge clk_56 or negedge reset_n) begin
        if (!reset_n) begin
            vbl_d           <= 1'b0;
            vblank_start_d1 <= 1'b0;
            de_d            <= 1'b0;
            ce_pix_d1       <= 1'b0;
            ui_x            <= 9'd0;
            ui_y            <= 9'd0;
            sub_x           <= 1'b0;
            sub_y           <= 1'b0;
            line_underflow  <= 1'b0;
            underflow_count <= 32'd0;
            line_ready      <= 2'b00;
            sram_req        <= 1'b0;
            sram_addr       <= 17'd0;
            pix_we          <= 1'b0;
            mask_we         <= 1'b0;
            pix_waddr       <= 10'd0;
            pix_wdata       <= 8'd0;
            mask_waddr      <= 7'd0;
            mask_wdata      <= 8'd0;
            pf_state        <= PF_IDLE;
            pf_buf          <= 1'b0;
            pf_widx         <= 8'd0;
            pf_hi_byte      <= 8'd0;
            pf_pix_base     <= 17'd0;
            pf_mask_base    <= 17'd0;
            bit_sel_d1      <= 3'd0;
            valid_d1        <= 1'b0;
        end else begin
            vbl_d           <= vbl;
            vblank_start_d1 <= vblank_start;
            de_d            <= de;
            ce_pix_d1       <= ce_pix_7m && de;
            pix_we          <= 1'b0;
            mask_we         <= 1'b0;

            if (sram_ack) begin
                sram_req <= 1'b0;
            end

            // Pipeline metadata 1 cycle to match synchronous M10K read output (pix_q_r/mask_q_r)
            bit_sel_d1 <= ui_x[2:0];
            valid_d1   <= ui_enabled && de && !line_underflow && line_ready[ui_y[0]];

            // Raster coordinate tracking: advance ui_x/sub_x 1 clk_56 cycle after ce_pix_7m
            // so ungated M10K pix_q_r/mask_q_r stay phase-locked with sd_compositor guest_rgb_pre.
            if (vblank_start) begin
                ui_x           <= 9'd0;
                ui_y           <= 9'd0;
                sub_x          <= 1'b0;
                sub_y          <= 1'b0;
                line_underflow <= 1'b0;
                line_ready     <= 2'b00;
            end else begin
                if (de_rise) begin
                    sub_x <= 1'b0;
                    ui_x  <= 9'd0;
                    if (ui_enabled && !line_ready[ui_y[0]]) begin
                        line_underflow <= 1'b1;
                        if (underflow_count != 32'hFFFF_FFFF) begin
                            underflow_count <= underflow_count + 32'd1;
                        end
                    end else begin
                        line_underflow <= 1'b0;
                    end
                end else if (de_fall) begin
                    line_underflow <= 1'b0;
                    ui_x           <= 9'd0;
                    sub_x          <= 1'b0;
                    if (scale_2x) begin
                        sub_y <= ~sub_y;
                        if (sub_y && ui_y < active_max_y) begin
                            ui_y <= ui_y + 9'd1;
                        end
                    end else begin
                        sub_y <= 1'b0;
                        if (ui_y < active_max_y) begin
                            ui_y <= ui_y + 9'd1;
                        end
                    end
                end else if (ce_pix_d1 && de) begin
                    if (scale_2x) begin
                        sub_x <= ~sub_x;
                        if (sub_x && ui_x < 9'd319) begin
                            ui_x <= ui_x + 9'd1;
                        end
                    end else if (ui_x < 9'd319) begin
                        ui_x <= ui_x + 9'd1;
                    end
                end
            end

            // Line prefetch FSM: start line 0 one cycle after vblank_start so sd_draw_engine's
            // atomic front_buf_sel/committed_mode flip is already registered.
            if (vblank_start_d1 && ui_enabled) begin
                pf_buf       <= 1'b0;
                pf_widx      <= 8'd0;
                pf_pix_base  <= front_pix_word;
                pf_mask_base <= front_mask_word;
                sram_req     <= 1'b1;
                sram_addr    <= front_pix_word;
                pf_state     <= PF_PIX_RD;
            end else if (!ui_enabled) begin
                pf_state <= PF_IDLE;
                sram_req <= 1'b0;
            end else begin
                case (pf_state)
                    PF_IDLE: begin
                        if (de_rise && (!scale_2x || !sub_y) && ui_y < active_max_y) begin : blk_next_line
                            reg [8:0] next_l;
                            next_l       = ui_y + 9'd1;
                            line_ready[next_l[0]] <= 1'b0;
                            pf_buf       <= next_l[0];
                            pf_widx      <= 8'd0;
                            pf_pix_base  <= front_pix_word  + ({8'd0, next_l} << 7) + ({8'd0, next_l} << 5);
                            pf_mask_base <= front_mask_word + ({8'd0, next_l} << 4) + ({8'd0, next_l} << 2);
                            sram_req     <= 1'b1;
                            sram_addr    <= front_pix_word  + ({8'd0, next_l} << 7) + ({8'd0, next_l} << 5);
                            pf_state     <= PF_PIX_RD;
                        end
                    end

                    PF_PIX_RD: begin
                        if (sram_ack) begin
                            pf_hi_byte <= sram_rdata[15:8];
                            pix_we     <= 1'b1;
                            pix_waddr  <= {pf_buf, pf_widx[7:0], 1'b0};
                            pix_wdata  <= sram_rdata[7:0];
                            pf_state   <= PF_PIX_HI;
                            // Overlap next SRAM read request while writing high byte on next cycle
                            if (pf_widx < 8'd159) begin
                                sram_req  <= 1'b1;
                                sram_addr <= pf_pix_base + {9'd0, pf_widx} + 17'd1;
                            end else begin
                                sram_req  <= 1'b1;
                                sram_addr <= pf_mask_base;
                            end
                        end
                    end

                    PF_PIX_HI: begin
                        pix_we    <= 1'b1;
                        pix_waddr <= {pf_buf, pf_widx[7:0], 1'b1};
                        pix_wdata <= pf_hi_byte;
                        if (pf_widx < 8'd159) begin
                            pf_widx  <= pf_widx + 8'd1;
                            pf_state <= PF_PIX_RD;
                        end else begin
                            pf_widx  <= 8'd0;
                            pf_state <= PF_MASK_RD;
                        end
                    end

                    PF_MASK_RD: begin
                        if (sram_ack) begin
                            pf_hi_byte <= sram_rdata[15:8];
                            mask_we    <= 1'b1;
                            mask_waddr <= {pf_buf, pf_widx[4:0], 1'b0};
                            mask_wdata <= sram_rdata[7:0];
                            pf_state   <= PF_MASK_HI;
                            if (pf_widx < 8'd19) begin
                                sram_req  <= 1'b1;
                                sram_addr <= pf_mask_base + {9'd0, pf_widx} + 17'd1;
                            end
                        end
                    end

                    PF_MASK_HI: begin
                        mask_we    <= 1'b1;
                        mask_waddr <= {pf_buf, pf_widx[4:0], 1'b1};
                        mask_wdata <= pf_hi_byte;
                        if (pf_widx < 8'd19) begin
                            pf_widx  <= pf_widx + 8'd1;
                            pf_state <= PF_MASK_RD;
                        end else begin
                            line_ready[pf_buf] <= 1'b1;
                            pf_state           <= PF_IDLE;
                        end
                    end

                    default: pf_state <= PF_IDLE;
                endcase
            end
        end
    end
endmodule
