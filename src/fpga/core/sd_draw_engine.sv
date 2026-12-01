// SPDX-License-Identifier: MIT
// Command-ring draw engine and atomic vblank swap coordinator on clk_56.
// Opcodes: 1=FILL_RECT, 2=BLIT_INDEXED, 3=EXPAND_MONO.
// Enforces destination clipping, staging source bounds, and atomic vblank buffer/palette flip.
module sd_draw_engine (
    input  wire        clk_56,
    input  wire        reset_n,

    // Control & ring interface
    input  wire [5:0]  producer_idx,
    output reg  [5:0]  consumer_idx,
    input  wire [31:0] present_req_gen,
    output reg  [31:0] completed_gen,
    input  wire [1:0]  req_mode,
    output reg  [1:0]  committed_mode,
    input  wire        vblank_start,
    output reg  [31:0] frame_counter,

    output reg         front_buf_sel,
    output reg         front_pal_sel,
    output wire        engine_busy,
    output reg         engine_err,
    output reg  [7:0]  error_code,
    input  wire        err_clear,

    // Command ring Port B read (512 x 32b M10K)
    output reg  [8:0]  ring_raddr,
    input  wire [31:0] ring_rdata,

    // SRAM arbiter Client 1 interface
    output reg         sram_req,
    output reg         sram_we,
    output reg  [1:0]  sram_be,
    output reg  [16:0] sram_addr,
    output reg  [15:0] sram_wdata,
    input  wire        sram_ack,
    input  wire [15:0] sram_rdata,
    input  wire        sram_fault
);
    localparam [7:0] OP_FILL_RECT    = 8'd1;
    localparam [7:0] OP_BLIT_INDEXED = 8'd2;
    localparam [7:0] OP_EXPAND_MONO  = 8'd3;

    localparam [7:0] ERR_NONE   = 8'h00;
    localparam [7:0] ERR_OPCODE = 8'h01;
    localparam [7:0] ERR_BUF    = 8'h02;
    localparam [7:0] ERR_FLAGS  = 8'h03;
    localparam [7:0] ERR_SRC    = 8'h04;
    localparam [7:0] ERR_FAULT  = 8'h05;

    localparam [4:0] ST_IDLE          = 5'd0;
    localparam [4:0] ST_FETCH_REQ     = 5'd1;
    localparam [4:0] ST_FETCH_WAIT    = 5'd2;
    localparam [4:0] ST_VALIDATE      = 5'd3;
    localparam [4:0] ST_VALIDATE2     = 5'd4;
    localparam [4:0] ST_FILL_PIX      = 5'd5;
    localparam [4:0] ST_FILL_PIX_W    = 5'd6;
    localparam [4:0] ST_ROW_MASK      = 5'd7;
    localparam [4:0] ST_ROW_MASK_RMW  = 5'd8;
    localparam [4:0] ST_ROW_MASK_WR   = 5'd9;
    localparam [4:0] ST_BLIT_RD       = 5'd10;
    localparam [4:0] ST_BLIT_WR       = 5'd11;
    localparam [4:0] ST_MONO_RD       = 5'd12;
    localparam [4:0] ST_MONO_WR       = 5'd13;
    localparam [4:0] ST_MONO_MASK_RD  = 5'd14;
    localparam [4:0] ST_MONO_MASK_WR  = 5'd15;
    localparam [4:0] ST_NEXT_ROW      = 5'd16;
    localparam [4:0] ST_CMD_DONE      = 5'd17;

    reg [4:0]  state;

    // Descriptor fields
    reg [2:0]  fetch_word;
    reg [7:0]  d_opcode, d_flags, d_color, d_buf_id;
    reg [15:0] d_x, d_y, d_w, d_h, d_stride;
    reg [31:0] d_src_addr, d_src_bytes;

    // Registered multiply for source extent check: (d_h - 1) * d_stride + min_row_bytes
    reg [31:0] val_min_row;
    reg [31:0] val_mul_rows;

    // Clipped coordinates & loop counters
    reg [8:0]  clip_x, clip_w, rem_x, cur_x;
    reg [7:0]  rem_y;
    reg [8:0]  src_col;
    reg [17:0] row_pix_byte;
    reg [16:0] row_mask_word;
    reg [17:0] row_src_byte;

    // Staging 16-bit read cache (reduces repeated SRAM reads along rows)
    reg        cache_valid;
    reg [16:0] cache_addr;
    reg [15:0] cache_data;

    // Row mask loop state
    reg [4:0]  mask_widx, mask_wend;
    reg [15:0] mask_cov_bits;

    reg [1:0]  mask_op;

    assign engine_busy = (state != ST_IDLE);

    wire [17:0] back_pix_base  = front_buf_sel ? 18'h00000 : 18'h14000;
    wire [16:0] back_mask_word = front_buf_sel ? 17'h14000 : 17'h15800;

    // Compute bit coverage [0..15] within mask word `widx` for span [x0 .. x0 + width - 1].
    function automatic [15:0] calc_mask_cov(input [8:0] x0, input [8:0] width, input [4:0] widx);
        integer b;
        reg [9:0] x_end;
        reg [9:0] px;
        begin
            x_end = {1'b0, x0} + {1'b0, width};
            for (b = 0; b < 16; b = b + 1) begin
                px = {1'b0, widx, 4'd0} + b[9:0];
                calc_mask_cov[b] = (px >= {1'b0, x0}) && (px < x_end);
            end
        end
    endfunction

    function automatic [4:0] calc_mask_wend(input [8:0] x0, input [8:0] width);
        /* verilator lint_off UNUSEDSIGNAL */
        reg [8:0] ex;
        /* verilator lint_on UNUSEDSIGNAL */
        begin
            ex = x0 + width - 9'd1;
            calc_mask_wend = ex[8:4];
        end
    endfunction

    always @(posedge clk_56 or negedge reset_n) begin
        if (!reset_n) begin
            state               <= ST_IDLE;
            consumer_idx        <= 6'd0;
            completed_gen       <= 32'd0;
            committed_mode      <= 2'd0;
            frame_counter       <= 32'd0;
            front_buf_sel       <= 1'b0;
            front_pal_sel       <= 1'b0;
            engine_err          <= 1'b0;
            error_code          <= ERR_NONE;
            ring_raddr          <= 9'd0;
            sram_req            <= 1'b0;
            sram_we             <= 1'b0;
            sram_be             <= 2'b00;
            sram_addr           <= 17'd0;
            sram_wdata          <= 16'd0;
            fetch_word          <= 3'd0;
            d_opcode            <= 8'd0;
            d_flags             <= 8'd0;
            d_color             <= 8'd0;
            d_buf_id            <= 8'd0;
            d_x                 <= 16'd0;
            d_y                 <= 16'd0;
            d_w                 <= 16'd0;
            d_h                 <= 16'd0;
            d_stride            <= 16'd0;
            d_src_addr          <= 32'd0;
            d_src_bytes         <= 32'd0;
            val_min_row         <= 32'd0;
            val_mul_rows        <= 32'd0;
            clip_x              <= 9'd0;
            clip_w              <= 9'd0;
            rem_x               <= 9'd0;
            cur_x               <= 9'd0;
            rem_y               <= 8'd0;
            src_col             <= 9'd0;
            row_pix_byte        <= 18'd0;
            row_mask_word       <= 17'd0;
            row_src_byte        <= 18'd0;
            cache_valid         <= 1'b0;
            cache_addr          <= 17'd0;
            cache_data          <= 16'd0;
            mask_widx           <= 5'd0;
            mask_wend           <= 5'd0;
            mask_cov_bits       <= 16'd0;
            mask_op             <= 2'd0;
        end else begin
            if (err_clear) begin
                engine_err <= 1'b0;
                error_code <= ERR_NONE;
            end

            if (vblank_start) begin
                frame_counter <= frame_counter + 32'd1;
            end

            if (sram_ack) begin
                sram_req <= 1'b0;
                if (sram_fault) begin
                    engine_err <= 1'b1;
                    error_code <= ERR_FAULT;
                end
            end

            case (state)
                ST_IDLE: begin
                    sram_req <= 1'b0;
                    // Commit mode and frame/palette swaps strictly at vblank_start while queue is drained.
                    if (vblank_start && (consumer_idx == producer_idx)) begin
                        if (req_mode != 2'd3) begin
                            committed_mode <= req_mode;
                        end
                        if (present_req_gen != completed_gen) begin
                            front_buf_sel <= ~front_buf_sel;
                            front_pal_sel <= ~front_pal_sel;
                            completed_gen <= present_req_gen;
                        end
                    end else if (consumer_idx != producer_idx) begin
                        fetch_word <= 3'd0;
                        ring_raddr <= {consumer_idx, 3'd0};
                        state      <= ST_FETCH_WAIT;
                    end
                end

                ST_FETCH_WAIT: begin
                    // M10K read takes 1 cycle; advance address for next descriptor word.
                    state <= ST_FETCH_REQ;
                end

                ST_FETCH_REQ: begin
                    case (fetch_word)
                        3'd0: begin
                            d_opcode <= ring_rdata[7:0];
                            d_flags  <= ring_rdata[15:8];
                            d_color  <= ring_rdata[23:16];
                            d_buf_id <= ring_rdata[31:24];
                        end
                        3'd1: begin
                            d_x <= ring_rdata[15:0];
                            d_y <= ring_rdata[31:16];
                        end
                        3'd2: begin
                            d_w <= ring_rdata[15:0];
                            d_h <= ring_rdata[31:16];
                        end
                        3'd3: d_src_addr  <= ring_rdata;
                        3'd4: d_stride    <= ring_rdata[15:0];
                        3'd5: d_src_bytes <= ring_rdata;
                        default: ;
                    endcase

                    if (fetch_word < 3'd5) begin
                        fetch_word <= fetch_word + 3'd1;
                        ring_raddr <= {consumer_idx, fetch_word + 3'd1};
                        state      <= ST_FETCH_WAIT;
                    end else begin
                        state <= ST_VALIDATE;
                    end
                end

                ST_VALIDATE: begin
                    if (d_opcode != OP_FILL_RECT && d_opcode != OP_BLIT_INDEXED && d_opcode != OP_EXPAND_MONO) begin
                        engine_err <= 1'b1;
                        error_code <= ERR_OPCODE;
                        state      <= ST_CMD_DONE;
                    end else if (d_flags[7:2] != 6'd0 || d_flags[1:0] == 2'b11) begin
                        engine_err <= 1'b1;
                        error_code <= ERR_FLAGS;
                        state      <= ST_CMD_DONE;
                    end else if (d_buf_id != 8'hFF && d_buf_id != {7'd0, ~front_buf_sel}) begin
                        engine_err <= 1'b1;
                        error_code <= ERR_BUF;
                        state      <= ST_CMD_DONE;
                    end else if (d_w == 16'd0 || d_h == 16'd0) begin
                        // Valid zero-area no-op.
                        state <= ST_CMD_DONE;
                    end else begin
                        mask_op <= d_flags[1:0];
                        if (d_opcode == OP_BLIT_INDEXED) begin
                            val_min_row  <= {16'd0, d_w};
                            val_mul_rows <= {16'd0, d_h - 16'd1} * {16'd0, d_stride};
                        end else if (d_opcode == OP_EXPAND_MONO) begin
                            val_min_row  <= ({16'd0, d_w} + 32'd7) >> 3;
                            val_mul_rows <= {16'd0, d_h - 16'd1} * {16'd0, d_stride};
                        end else begin
                            val_min_row  <= 32'd0;
                            val_mul_rows <= 32'd0;
                        end
                        state <= ST_VALIDATE2;
                    end
                end

                ST_VALIDATE2: begin
                    if ((d_opcode == OP_BLIT_INDEXED || d_opcode == OP_EXPAND_MONO) &&
                        (d_src_addr < 32'h0002_E000 || d_src_addr >= 32'h0004_0000 ||
                         d_src_bytes == 32'd0 ||
                         ({1'b0, d_src_addr} + {1'b0, d_src_bytes}) > 33'h00004_0000 ||
                         {16'd0, d_stride} < val_min_row ||
                         ({1'b0, val_mul_rows} + {1'b0, val_min_row}) > {1'b0, d_src_bytes})) begin
                        engine_err <= 1'b1;
                        error_code <= ERR_SRC;
                        state      <= ST_CMD_DONE;
                    end else if (d_x >= 16'd320 || d_y >= 16'd240) begin
                        // Completely outside canvas after validation -> valid clipped no-op.
                        state <= ST_CMD_DONE;
                    end else begin : blk_clip_init
                        reg [8:0] cx, cw;
                        reg [7:0] cy, ch;
                        cx = d_x[8:0];
                        cy = d_y[7:0];
                        cw = (d_w > (16'd320 - d_x)) ? (9'd320 - cx) : d_w[8:0];
                        ch = (d_h > (16'd240 - d_y)) ? (8'd240 - cy) : d_h[7:0];

                        clip_x        <= cx;
                        clip_w        <= cw;
                        cur_x         <= cx;
                        rem_x         <= cw;
                        rem_y         <= ch;
                        src_col       <= 9'd0;
                        row_pix_byte  <= back_pix_base + ({10'd0, cy} << 8) + ({10'd0, cy} << 6);
                        row_mask_word <= back_mask_word + ({9'd0, cy} << 4) + ({9'd0, cy} << 2);
                        row_src_byte  <= d_src_addr[17:0];
                        cache_valid   <= 1'b0;

                        if (d_opcode == OP_FILL_RECT) begin
                            state <= ST_FILL_PIX;
                        end else if (d_opcode == OP_BLIT_INDEXED) begin
                            state <= ST_BLIT_RD;
                        end else begin
                            state <= ST_MONO_RD;
                        end
                    end
                end

                // ---- Opcode 1: FILL_RECT ----
                ST_FILL_PIX: begin
                    if (rem_x == 9'd0) begin
                        if (mask_op != 2'd0) begin
                            mask_widx <= clip_x[8:4];
                            mask_wend <= calc_mask_wend(clip_x, clip_w);
                            state     <= ST_ROW_MASK;
                        end else begin
                            state <= ST_NEXT_ROW;
                        end
                    end else begin : blk_fill_issue
                        reg [17:0] dst_byte;
                        dst_byte   = row_pix_byte + {9'd0, cur_x};
                        sram_req   <= 1'b1;
                        sram_we    <= 1'b1;
                        sram_addr  <= dst_byte[17:1];
                        sram_wdata <= {d_color, d_color};
                        if (!dst_byte[0] && rem_x >= 9'd2) begin
                            sram_be <= 2'b11;
                            cur_x   <= cur_x + 9'd2;
                            rem_x   <= rem_x - 9'd2;
                        end else begin
                            sram_be <= dst_byte[0] ? 2'b10 : 2'b01;
                            cur_x   <= cur_x + 9'd1;
                            rem_x   <= rem_x - 9'd1;
                        end
                        state <= ST_FILL_PIX_W;
                    end
                end

                ST_FILL_PIX_W: begin
                    if (sram_ack) begin
                        state <= ST_FILL_PIX;
                    end
                end

                // ---- Shared solid-span row mask updater ----
                ST_ROW_MASK: begin : blk_mask_prep
                    reg [15:0] cov;
                    cov           = calc_mask_cov(clip_x, clip_w, mask_widx);
                    mask_cov_bits <= cov;
                    sram_req      <= 1'b1;
                    sram_addr     <= row_mask_word + {12'd0, mask_widx};
                    sram_be       <= 2'b11;
                    if (cov == 16'hFFFF) begin
                        sram_we    <= 1'b1;
                        sram_wdata <= (mask_op == 2'd1) ? 16'hFFFF : 16'h0000;
                        state      <= ST_ROW_MASK_WR;
                    end else begin
                        sram_we <= 1'b0;
                        state   <= ST_ROW_MASK_RMW;
                    end
                end

                ST_ROW_MASK_RMW: begin
                    if (sram_ack) begin
                        sram_req   <= 1'b1;
                        sram_we    <= 1'b1;
                        sram_addr  <= row_mask_word + {12'd0, mask_widx};
                        sram_be    <= 2'b11;
                        sram_wdata <= (mask_op == 2'd1) ? (sram_rdata | mask_cov_bits)
                                                        : (sram_rdata & ~mask_cov_bits);
                        state      <= ST_ROW_MASK_WR;
                    end
                end

                ST_ROW_MASK_WR: begin
                    if (sram_ack) begin
                        if (mask_widx < mask_wend) begin
                            mask_widx <= mask_widx + 5'd1;
                            state     <= ST_ROW_MASK;
                        end else begin
                            state <= ST_NEXT_ROW;
                        end
                    end
                end

                // ---- Opcode 2: BLIT_INDEXED ----
                ST_BLIT_RD: begin
                    if (src_col >= clip_w) begin
                        if (mask_op != 2'd0) begin
                            mask_widx <= clip_x[8:4];
                            mask_wend <= calc_mask_wend(clip_x, clip_w);
                            state     <= ST_ROW_MASK;
                        end else begin
                            state <= ST_NEXT_ROW;
                        end
                    end else begin : blk_blit_src
                        reg [17:0] sb, db;
                        reg [7:0]  px;
                        sb = row_src_byte + {9'd0, src_col};
                        db = row_pix_byte + {9'd0, cur_x};
                        if (cache_valid && cache_addr == sb[17:1]) begin
                            px         = sb[0] ? cache_data[15:8] : cache_data[7:0];
                            sram_req   <= 1'b1;
                            sram_we    <= 1'b1;
                            sram_addr  <= db[17:1];
                            sram_be    <= db[0] ? 2'b10 : 2'b01;
                            sram_wdata <= {px, px};
                            cur_x      <= cur_x + 9'd1;
                            src_col    <= src_col + 9'd1;
                            state      <= ST_BLIT_WR;
                        end else if (sram_ack) begin
                            cache_valid <= 1'b1;
                            cache_addr  <= sb[17:1];
                            cache_data  <= sram_rdata;
                            px          = sb[0] ? sram_rdata[15:8] : sram_rdata[7:0];
                            sram_req    <= 1'b1;
                            sram_we     <= 1'b1;
                            sram_addr   <= db[17:1];
                            sram_be     <= db[0] ? 2'b10 : 2'b01;
                            sram_wdata  <= {px, px};
                            cur_x       <= cur_x + 9'd1;
                            src_col     <= src_col + 9'd1;
                            state       <= ST_BLIT_WR;
                        end else if (!sram_req) begin
                            sram_req  <= 1'b1;
                            sram_we   <= 1'b0;
                            sram_be   <= 2'b11;
                            sram_addr <= sb[17:1];
                        end
                    end
                end

                ST_BLIT_WR: begin
                    if (sram_ack) begin
                        state <= ST_BLIT_RD;
                    end
                end

                // ---- Opcode 3: EXPAND_MONO ----
                ST_MONO_RD: begin
                    if (src_col >= clip_w) begin
                        state <= ST_NEXT_ROW;
                    end else begin : blk_mono_src
                        reg [17:0] sb, db;
                        reg [7:0]  src_byte;
                        reg        bit_on;
                        sb = row_src_byte + {12'd0, src_col[8:3]};
                        db = row_pix_byte + {9'd0, cur_x};
                        if (cache_valid && cache_addr == sb[17:1]) begin
                            src_byte = sb[0] ? cache_data[15:8] : cache_data[7:0];
                            bit_on   = src_byte[src_col[2:0]];
                            if (bit_on) begin
                                sram_req   <= 1'b1;
                                sram_we    <= 1'b1;
                                sram_addr  <= db[17:1];
                                sram_be    <= db[0] ? 2'b10 : 2'b01;
                                sram_wdata <= {d_color, d_color};
                                state      <= ST_MONO_WR;
                            end else begin
                                cur_x   <= cur_x + 9'd1;
                                src_col <= src_col + 9'd1;
                            end
                        end else if (sram_ack) begin
                            cache_valid <= 1'b1;
                            cache_addr  <= sb[17:1];
                            cache_data  <= sram_rdata;
                            src_byte    = sb[0] ? sram_rdata[15:8] : sram_rdata[7:0];
                            bit_on      = src_byte[src_col[2:0]];
                            if (bit_on) begin
                                sram_req   <= 1'b1;
                                sram_we    <= 1'b1;
                                sram_addr  <= db[17:1];
                                sram_be    <= db[0] ? 2'b10 : 2'b01;
                                sram_wdata <= {d_color, d_color};
                                state      <= ST_MONO_WR;
                            end else begin
                                cur_x   <= cur_x + 9'd1;
                                src_col <= src_col + 9'd1;
                            end
                        end else if (!sram_req) begin
                            sram_req  <= 1'b1;
                            sram_we   <= 1'b0;
                            sram_be   <= 2'b11;
                            sram_addr <= sb[17:1];
                        end
                    end
                end

                ST_MONO_WR: begin
                    if (sram_ack) begin
                        if (mask_op != 2'd0) begin
                            sram_req  <= 1'b1;
                            sram_we   <= 1'b0;
                            sram_be   <= 2'b11;
                            sram_addr <= row_mask_word + {12'd0, cur_x[8:4]};
                            state     <= ST_MONO_MASK_RD;
                        end else begin
                            cur_x   <= cur_x + 9'd1;
                            src_col <= src_col + 9'd1;
                            state   <= ST_MONO_RD;
                        end
                    end
                end

                ST_MONO_MASK_RD: begin
                    if (sram_ack) begin : blk_mono_mask
                        reg [15:0] next_mask, bit_mask;
                        bit_mask  = 16'h0001 << cur_x[3:0];
                        next_mask = (mask_op == 2'd1) ? (sram_rdata | bit_mask)
                                                      : (sram_rdata & ~bit_mask);
                        sram_req   <= 1'b1;
                        sram_we    <= 1'b1;
                        sram_addr  <= row_mask_word + {12'd0, cur_x[8:4]};
                        sram_be    <= 2'b11;
                        sram_wdata <= next_mask;
                        state      <= ST_MONO_MASK_WR;
                    end
                end

                ST_MONO_MASK_WR: begin
                    if (sram_ack) begin
                        cur_x   <= cur_x + 9'd1;
                        src_col <= src_col + 9'd1;
                        state   <= ST_MONO_RD;
                    end
                end

                ST_NEXT_ROW: begin
                    if (rem_y <= 8'd1) begin
                        state <= ST_CMD_DONE;
                    end else begin
                        rem_y         <= rem_y - 8'd1;
                        cur_x         <= clip_x;
                        rem_x         <= clip_w;
                        src_col       <= 9'd0;
                        row_pix_byte  <= row_pix_byte + 18'd320;
                        row_mask_word <= row_mask_word + 17'd20;
                        row_src_byte  <= row_src_byte + {2'd0, d_stride};
                        cache_valid   <= 1'b0;
                        if (d_opcode == OP_FILL_RECT) begin
                            state <= ST_FILL_PIX;
                        end else if (d_opcode == OP_BLIT_INDEXED) begin
                            state <= ST_BLIT_RD;
                        end else begin
                            state <= ST_MONO_RD;
                        end
                    end
                end

                ST_CMD_DONE: begin
                    consumer_idx <= consumer_idx + 6'd1;
                    state        <= ST_IDLE;
                end

                default: state <= ST_IDLE;
            endcase
        end
    end
endmodule
