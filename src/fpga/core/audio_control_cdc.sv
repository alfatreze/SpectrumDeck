// Latest-value settings, not an event queue. The complete control word crosses
// coherently; intermediate settings may coalesce while a transfer is occupied.
// Both ends assert reset together, including on audio PLL lock loss. Physical
// mailbox max/min and first-stage synchronizer contracts remain mandatory.
module audio_control_cdc #(
    parameter WIDTH = 7
) (
    input wire control_clk, audio_clk, async_reset_n,
    input wire [WIDTH-1:0] controls,
    output reg [WIDTH-1:0] audio_controls,
    output reg controls_valid,
    output wire audio_reset_n
);
    wire control_reset_n;
    reset_release source_release(control_clk, async_reset_n, control_reset_n);
    reset_release audio_release(audio_clk, async_reset_n, audio_reset_n);
    reg sent;
    reg [WIDTH-1:0] last_sent;
    wire ready, valid;
    wire [WIDTH-1:0] received;
    wire changed = !sent || controls != last_sent;
    cdc_mailbox #(.WIDTH(WIDTH)) settings (
        .src_clk(control_clk), .src_reset_n(control_reset_n),
        .src_valid(changed), .src_ready(ready), .src_data(controls),
        .dst_clk(audio_clk), .dst_reset_n(audio_reset_n),
        .dst_valid(valid), .dst_ready(1'b1), .dst_data(received)
    );
    always @(posedge control_clk or negedge control_reset_n) begin
        if (!control_reset_n) begin sent <= 0; last_sent <= 0; end
        else if (changed && ready) begin sent <= 1; last_sent <= controls; end
    end
    always @(posedge audio_clk or negedge audio_reset_n) begin
        if (!audio_reset_n) begin audio_controls <= 0; controls_valid <= 0; end
        else if (valid) begin audio_controls <= received; controls_valid <= 1; end
    end
endmodule
