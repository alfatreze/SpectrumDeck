// Exact replacement for constant TRACK_TIME / an 8-bit sector count.
// Division is evaluated at elaboration, not implemented as a runtime divider.
// One enabled clock edge reads the ROM. Zero preserves the original fallback.
module track_time_rom #(parameter [19:0] CYCLES = 20'd4000)(
    input wire clk, enable,
    input wire [7:0] sectors,
    output reg [19:0] track_cycles
);
    localparam [19:0] TRACK_TIME = CYCLES * 8'd200;
    (* ramstyle = "M10K" *) reg [19:0] values [0:255];
    integer n;
    initial begin
        values[0] = CYCLES;
        for (n=1;n<256;n=n+1) values[n] = TRACK_TIME / n;
    end
    always @(posedge clk) if(enable) track_cycles <= values[sectors];
endmodule
