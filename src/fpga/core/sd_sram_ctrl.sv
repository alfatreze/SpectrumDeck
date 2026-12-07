// SPDX-License-Identifier: MIT
// 256 KB Asynchronous SRAM (128K x 16 AS6C2016-55BIN) controller and arbiter on clk_56.
// Strict scanout priority (Client 0 > Draw > CPU) and hardware front-buffer write immunity.
module sd_sram_ctrl (
    input  wire        clk_56,
    input  wire        reset_n,
    input  wire        front_buf_sel,
    input  wire        fault_clear,
    output reg         front_write_fault,

    // Client 0: Scanout (read-only, highest priority)
    input  wire        scan_req,
    input  wire [16:0] scan_addr,
    output reg         scan_ack,
    output reg  [15:0] scan_rdata,

    // Client 1: Draw engine (read/write)
    input  wire        draw_req,
    input  wire        draw_we,
    input  wire [1:0]  draw_be,
    input  wire [16:0] draw_addr,
    input  wire [15:0] draw_wdata,
    output reg         draw_ack,
    output reg  [15:0] draw_rdata,
    output reg         draw_fault,

    // Client 2: Supervisor CPU (read/write)
    input  wire        cpu_req,
    input  wire        cpu_we,
    input  wire [1:0]  cpu_be,
    input  wire [16:0] cpu_addr,
    input  wire [15:0] cpu_wdata,
    output reg         cpu_ack,
    output reg  [15:0] cpu_rdata,
    output reg         cpu_fault,

    // Physical SRAM interface (split tri-state)
    output reg  [16:0] sram_a,
    output reg  [15:0] sram_dq_out,
    output reg         sram_dq_oe,
    input  wire [15:0] sram_dq_in,
    output reg         sram_oe_n,
    output reg         sram_we_n,
    output reg         sram_ub_n,
    output reg         sram_lb_n
);
    localparam [3:0] ST_IDLE     = 4'd0;
    localparam [3:0] ST_RD_ADDR  = 4'd1;
    localparam [3:0] ST_RD_W1    = 4'd2;
    localparam [3:0] ST_RD_W2    = 4'd3;
    localparam [3:0] ST_RD_W3    = 4'd4;
    localparam [3:0] ST_WR_SETUP = 4'd5;
    localparam [3:0] ST_WR_P1    = 4'd6;
    localparam [3:0] ST_WR_P2    = 4'd7;
    localparam [3:0] ST_WR_P3    = 4'd8;
    localparam [3:0] ST_WR_HOLD  = 4'd9;

    localparam [1:0] CL_SCAN = 2'd0;
    localparam [1:0] CL_DRAW = 2'd1;
    localparam [1:0] CL_CPU  = 2'd2;

    reg [3:0] state;
    reg [1:0] active_client;

    // Front-buffer word ranges (320x288 double-buffered):
    //   Buffer 0: Pixel A 0x00000..0x0B3FF, Mask A 0x16800..0x17E7F
    //   Buffer 1: Pixel B 0x0B400..0x167FF, Mask B 0x17E80..0x194FF
    function automatic is_front_word(input front_sel, input [16:0] waddr);
        begin
            if (!front_sel) begin
                is_front_word = (waddr <= 17'h0B3FF) ||
                                (waddr >= 17'h16800 && waddr <= 17'h17E7F);
            end else begin
                is_front_word = (waddr >= 17'h0B400 && waddr <= 17'h167FF) ||
                                (waddr >= 17'h17E80 && waddr <= 17'h194FF);
            end
        end
    endfunction

    wire scan_pending = scan_req && !scan_ack;
    wire draw_pending = draw_req && !draw_ack;
    wire cpu_pending  = cpu_req  && !cpu_ack;

    always @(posedge clk_56 or negedge reset_n) begin
        if (!reset_n) begin
            state             <= ST_IDLE;
            active_client     <= CL_SCAN;
            front_write_fault <= 1'b0;
            scan_ack          <= 1'b0;
            scan_rdata        <= 16'd0;
            draw_ack          <= 1'b0;
            draw_rdata        <= 16'd0;
            draw_fault        <= 1'b0;
            cpu_ack           <= 1'b0;
            cpu_rdata         <= 16'd0;
            cpu_fault         <= 1'b0;
            sram_a            <= 17'd0;
            sram_dq_out       <= 16'd0;
            sram_dq_oe        <= 1'b0;
            sram_oe_n         <= 1'b1;
            sram_we_n         <= 1'b1;
            sram_ub_n         <= 1'b1;
            sram_lb_n         <= 1'b1;
        end else begin
            scan_ack   <= 1'b0;
            draw_ack   <= 1'b0;
            draw_fault <= 1'b0;
            cpu_ack    <= 1'b0;
            cpu_fault  <= 1'b0;

            if (fault_clear) begin
                front_write_fault <= 1'b0;
            end

            case (state)
                ST_IDLE: begin
                    sram_oe_n  <= 1'b1;
                    sram_we_n  <= 1'b1;
                    sram_dq_oe <= 1'b0;
                    sram_ub_n  <= 1'b1;
                    sram_lb_n  <= 1'b1;

                    if (scan_pending) begin
                        active_client <= CL_SCAN;
                        sram_a        <= scan_addr;
                        sram_oe_n     <= 1'b0;
                        sram_ub_n     <= 1'b0;
                        sram_lb_n     <= 1'b0;
                        state         <= ST_RD_ADDR;
                    end else if (draw_pending) begin
                        if (draw_we && is_front_word(front_buf_sel, draw_addr)) begin
                            front_write_fault <= 1'b1;
                            draw_ack          <= 1'b1;
                            draw_fault        <= 1'b1;
                        end else if (draw_we) begin
                            active_client <= CL_DRAW;
                            sram_a        <= draw_addr;
                            sram_dq_out   <= draw_wdata;
                            sram_ub_n     <= ~draw_be[1];
                            sram_lb_n     <= ~draw_be[0];
                            state         <= ST_WR_SETUP;
                        end else begin
                            active_client <= CL_DRAW;
                            sram_a        <= draw_addr;
                            sram_oe_n     <= 1'b0;
                            sram_ub_n     <= 1'b0;
                            sram_lb_n     <= 1'b0;
                            state         <= ST_RD_ADDR;
                        end
                    end else if (cpu_pending) begin
                        if (cpu_we && is_front_word(front_buf_sel, cpu_addr)) begin
                            front_write_fault <= 1'b1;
                            cpu_ack           <= 1'b1;
                            cpu_fault         <= 1'b1;
                        end else if (cpu_we) begin
                            active_client <= CL_CPU;
                            sram_a        <= cpu_addr;
                            sram_dq_out   <= cpu_wdata;
                            sram_ub_n     <= ~cpu_be[1];
                            sram_lb_n     <= ~cpu_be[0];
                            state         <= ST_WR_SETUP;
                        end else begin
                            active_client <= CL_CPU;
                            sram_a        <= cpu_addr;
                            sram_oe_n     <= 1'b0;
                            sram_ub_n     <= 1'b0;
                            sram_lb_n     <= 1'b0;
                            state         <= ST_RD_ADDR;
                        end
                    end
                end

                ST_RD_ADDR: state <= ST_RD_W1;
                ST_RD_W1:   state <= ST_RD_W2;
                ST_RD_W2:   state <= ST_RD_W3;
                ST_RD_W3: begin
                    sram_oe_n <= 1'b1;
                    sram_ub_n <= 1'b1;
                    sram_lb_n <= 1'b1;
                    if (active_client == CL_SCAN) begin
                        scan_rdata <= sram_dq_in;
                        scan_ack   <= 1'b1;
                    end else if (active_client == CL_DRAW) begin
                        draw_rdata <= sram_dq_in;
                        draw_ack   <= 1'b1;
                    end else begin
                        cpu_rdata  <= sram_dq_in;
                        cpu_ack    <= 1'b1;
                    end
                    state <= ST_IDLE;
                end

                ST_WR_SETUP: begin
                    // Drive data bus and assert WE# after full turnaround from any prior OE#.
                    sram_dq_oe <= 1'b1;
                    sram_we_n  <= 1'b0;
                    state      <= ST_WR_P1;
                end

                ST_WR_P1: state <= ST_WR_P2;
                ST_WR_P2: state <= ST_WR_P3;
                ST_WR_P3: begin
                    // Deassert WE# while holding address and data stable through WR_HOLD.
                    sram_we_n <= 1'b1;
                    if (active_client == CL_DRAW) begin
                        draw_ack <= 1'b1;
                    end else begin
                        cpu_ack  <= 1'b1;
                    end
                    state <= ST_WR_HOLD;
                end

                ST_WR_HOLD: begin
                    sram_dq_oe <= 1'b0;
                    sram_ub_n  <= 1'b1;
                    sram_lb_n  <= 1'b1;
                    state      <= ST_IDLE;
                end

                default: begin
                    sram_oe_n  <= 1'b1;
                    sram_we_n  <= 1'b1;
                    sram_dq_oe <= 1'b0;
                    sram_ub_n  <= 1'b1;
                    sram_lb_n  <= 1'b1;
                    state      <= ST_IDLE;
                end
            endcase
        end
    end
`ifdef FORMAL
`include "sd_sram_ctrl_formal.svh"
`endif
endmodule
