`timescale 1ns/1ps
// Behavioral dual-port registered RAM model matching src/fpga/apf/mf_datatable.v
// (256 x 32-bit, outdata_reg_a/b = CLOCK0/CLOCK1).
module mf_datatable (
    input  wire [7:0]  address_a,
    input  wire [7:0]  address_b,
    input  wire        clock_a,
    input  wire        clock_b,
    input  wire [31:0] data_a,
    input  wire [31:0] data_b,
    input  wire        wren_a,
    input  wire        wren_b,
    output reg  [31:0] q_a,
    output reg  [31:0] q_b
);
    reg [31:0] mem [0:255];
    reg [31:0] ram_q_a;
    reg [31:0] ram_q_b;
    integer i;
    initial begin
        for (i = 0; i < 256; i = i + 1) mem[i] = 32'h00000000;
        ram_q_a = 32'h0;
        ram_q_b = 32'h0;
        q_a = 32'h0;
        q_b = 32'h0;
    end
    always @(posedge clock_a) begin
        if (wren_a) begin
            mem[address_a] <= data_a;
            ram_q_a <= data_a;
        end else begin
            ram_q_a <= mem[address_a];
        end
        q_a <= ram_q_a;
    end
    always @(posedge clock_b) begin
        if (wren_b) begin
            mem[address_b] <= data_b;
            ram_q_b <= data_b;
        end else begin
            ram_q_b <= mem[address_b];
        end
        q_b <= ram_q_b;
    end
endmodule
