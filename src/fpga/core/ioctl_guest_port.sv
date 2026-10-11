// Related-clock IOCTL boundary: ce_7mp is derived from clk_sys. All payload,
// routing and write levels are captured on the same clk_sys edge. Ordinary
// setup/hold timing MUST pass; this is not an asynchronous synchronizer.
// The source prepares data one supervisor edge before asserting wr, holds wr
// for two edges, then advances address. Consumers get the same delayed tuple.
module ioctl_guest_port(
    input wire clk, reset_n,
    input wire download, wr,
    input wire [31:0] addr,
    input wire [7:0] data, index,
    input wire [15:0] id,
    output reg guest_download, guest_wr, guest_wr_pulse,
    output reg [31:0] guest_addr,
    output reg [7:0] guest_data, guest_index,
    output reg [15:0] guest_id,
    output reg guest_rom_load
);
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            guest_download <= 0;
            guest_wr <= 0;
            guest_wr_pulse <= 0;
            guest_addr <= 0;
            guest_data <= 0;
            guest_index <= 0;
            guest_id <= 0;
            guest_rom_load <= 0;
        end else begin
            guest_download <= download;
            guest_wr <= wr;
            guest_wr_pulse <= wr && !guest_wr;
            guest_addr <= addr;
            guest_data <= data;
            guest_index <= index;
            guest_id <= id;
            // Decode from the same source tuple, without another cycle of latency.
            guest_rom_load <= download && (id == 16'h0200);
        end
    end
endmodule
