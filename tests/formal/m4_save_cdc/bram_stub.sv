module bram_block_dp #(
    parameter DATA = 32,
    parameter ADDR = 7
) (
    input  wire            a_clk,
    input  wire            a_wr,
    input  wire [ADDR-1:0] a_addr,
    input  wire [DATA-1:0] a_din,
    output wire [DATA-1:0] a_dout,
    input  wire            b_clk,
    input  wire            b_wr,
    input  wire [ADDR-1:0] b_addr,
    input  wire [DATA-1:0] b_din,
    output wire [DATA-1:0] b_dout
);
    assign a_dout = {DATA{1'b0}};
    assign b_dout = {DATA{1'b0}};
endmodule
