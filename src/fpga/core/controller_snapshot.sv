// Transfer changed button levels as a coherent snapshot. The APF pad receiver
// holds each word for >=1632 src edges; this mailbox completes in <120 src
// edges at the supported 74.25 MHz / 7 MHz clocks. A stopped receiver coalesces
// changes to the latest level; it cannot preserve taps while that clock stops.
module controller_snapshot(
    input wire src_clk, src_reset_n,
    input wire [15:0] buttons,
    input wire dst_clk, dst_reset_n,
    output reg [15:0] sampled_buttons
);
    reg [15:0] sent_buttons;
    wire ready, valid;
    wire [15:0] payload;
    wire changed = buttons != sent_buttons;
    cdc_mailbox #(.WIDTH(16)) transfer(
        .src_clk(src_clk), .src_reset_n(src_reset_n),
        .src_valid(changed), .src_ready(ready), .src_data(buttons),
        .dst_clk(dst_clk), .dst_reset_n(dst_reset_n),
        .dst_valid(valid), .dst_ready(1'b1), .dst_data(payload)
    );
    always @(posedge src_clk or negedge src_reset_n)
        if (!src_reset_n) sent_buttons <= 0;
        else if (ready && changed) sent_buttons <= buttons;
    always @(posedge dst_clk or negedge dst_reset_n)
        if (!dst_reset_n) sampled_buttons <= 0;
        else if (valid) sampled_buttons <= payload;
endmodule
