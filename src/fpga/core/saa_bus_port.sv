// Related clk_sys -> clk_aud bus capture. Capture every write field together;
// receiver decode/write muxes then operate entirely in the audio clock domain.
// All capture/local paths use ordinary setup/hold timing, without CE exceptions.
module saa_bus_port(
    input wire clk, reset_n,
    input wire cs_n, a0, wr_n,
    input wire [7:0] data,
    output reg local_cs_n, local_a0, local_wr_n,
    output reg local_reset_n = 0,
    output reg [7:0] local_data
);
    always @(posedge clk) begin
        // Delay reset with the transaction so a write coincident with reset
        // cannot be discarded/replayed differently at the receiving interface.
        local_reset_n <= reset_n;
        local_cs_n <= cs_n;
        local_a0 <= a0;
        local_wr_n <= wr_n;
        local_data <= data;
    end
endmodule
