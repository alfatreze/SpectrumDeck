// Asynchronous assertion, three local clock edges before reset release.
// Only this synchronizer chain may ignore asynchronous recovery/removal timing.
module reset_release(input wire clk, input wire async_reset_n, output wire reset_n);
    (* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED", preserve *)
    reg [2:0] release_pipe = 3'b000;
    always @(posedge clk or negedge async_reset_n)
        if (!async_reset_n) release_pipe <= 3'b000;
        else release_pipe <= {release_pipe[1:0], 1'b1};
    assign reset_n = release_pipe[2];
`ifdef FORMAL
`include "reset_release_formal.svh"
`endif
endmodule
