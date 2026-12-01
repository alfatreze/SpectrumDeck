// SPDX-License-Identifier: MIT
// Top wrapper for SymbiYosys formal verification of sd_sram_ctrl.
module sd_sram_gfx_top (
    input  wire        clk_56,
    input  wire        reset_n,
    input  wire        front_buf_sel,
    input  wire        fault_clear,

    input  wire        scan_req,
    input  wire [16:0] scan_addr,

    input  wire        draw_req,
    input  wire        draw_we,
    input  wire [1:0]  draw_be,
    input  wire [16:0] draw_addr,
    input  wire [15:0] draw_wdata,

    input  wire        cpu_req,
    input  wire        cpu_we,
    input  wire [1:0]  cpu_be,
    input  wire [16:0] cpu_addr,
    input  wire [15:0] cpu_wdata,

    input  wire [15:0] sram_dq_in
);
    wire        front_write_fault;
    wire        scan_ack;
    wire [15:0] scan_rdata;
    wire        draw_ack, draw_fault;
    wire [15:0] draw_rdata;
    wire        cpu_ack, cpu_fault;
    wire [15:0] cpu_rdata;
    wire [16:0] sram_a;
    wire [15:0] sram_dq_out;
    wire        sram_dq_oe;
    wire        sram_oe_n, sram_we_n, sram_ub_n, sram_lb_n;

    sd_sram_ctrl dut (
        .clk_56            (clk_56),
        .reset_n           (reset_n),
        .front_buf_sel     (front_buf_sel),
        .fault_clear       (fault_clear),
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
        .cpu_req           (cpu_req),
        .cpu_we            (cpu_we),
        .cpu_be            (cpu_be),
        .cpu_addr          (cpu_addr),
        .cpu_wdata         (cpu_wdata),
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
endmodule
