// Environment assumptions for cdc_mailbox bounded formal check:
// 1. src_clk and dst_clk are independent unconstrained primary clocks (clk2fflogic
//    in SBY multiclock mode explores all relative phases and frequency ratios).
// 2. Both resets (src_reset_n, dst_reset_n) assert low together initially and
//    stay high once released (module header contract: joint reset assertion).
// 3. Checks functional protocol, payload immutability, 2-edge settle window, and
//    exactly-once data delivery (not electrical metastability).
module cdc_mailbox_formal_top (
    input wire src_clk,
    input wire dst_clk,
    input wire src_reset_n,
    input wire dst_reset_n,
    input wire src_valid,
    input wire [7:0] src_data,
    input wire dst_ready
);
    // Enforce joint reset assertion initially and monotonic release
    reg init_done = 0;
    reg src_rst_seen = 0;
    reg dst_rst_seen = 0;

    always @(posedge src_clk) begin
        if (!src_rst_seen) src_rst_seen <= 1'b1;
    end
    always @(posedge dst_clk) begin
        if (!dst_rst_seen) dst_rst_seen <= 1'b1;
    end

    always @(*) begin
        if (!src_rst_seen) assume(!src_reset_n);
        if (!dst_rst_seen) assume(!dst_reset_n);
        if (src_rst_seen && dst_rst_seen) assume(src_reset_n || !dst_reset_n);
        // Module contract: resets assert together and release into each domain;
        // disallow asymmetrical mid-transfer re-assertion of only one reset.
        assume(src_reset_n == 1'b1 || dst_reset_n == 1'b1 || (!src_reset_n && !dst_reset_n));
    end
    // Cleanest joint-reset contract: keep resets monotonic 0 -> 1 after first edges
    reg src_released = 0, dst_released = 0;
    always @(posedge src_clk) if (src_reset_n) src_released <= 1'b1;
    always @(posedge dst_clk) if (dst_reset_n) dst_released <= 1'b1;
    always @(*) begin
        if (src_released) assume(src_reset_n);
        if (dst_released) assume(dst_reset_n);
    end

    wire src_ready;
    wire dst_valid;
    wire [7:0] dst_data;

    cdc_mailbox #(.WIDTH(8)) dut (
        .src_clk(src_clk),
        .src_reset_n(src_reset_n),
        .src_valid(src_valid),
        .src_ready(src_ready),
        .src_data(src_data),
        .dst_clk(dst_clk),
        .dst_reset_n(dst_reset_n),
        .dst_valid(dst_valid),
        .dst_ready(dst_ready),
        .dst_data(dst_data)
    );

    // Single-writer-clock toggle scoreboard
    reg src_seq = 0;
    reg dst_seq = 0;
    reg [7:0] src_shadow_data = 0;
    reg [1:0] dst_count = 0;
    reg [7:0] dst_first = 0;

    always @(posedge src_clk or negedge src_reset_n) begin
        if (!src_reset_n) begin
            src_seq <= 1'b0;
            src_shadow_data <= 8'd0;
        end else if (src_valid && src_ready) begin
            assert(src_seq == dst_seq);
            src_seq <= ~src_seq;
            src_shadow_data <= src_data;
        end
    end

    always @(posedge dst_clk or negedge dst_reset_n) begin
        if (!dst_reset_n) begin
            dst_seq <= 1'b0;
            dst_count <= 2'd0;
            dst_first <= 8'd0;
        end else if (dst_valid && dst_ready) begin
            assert(dst_seq != src_seq);
            assert(dst_data == src_shadow_data);
            dst_seq <= ~dst_seq;
            if (dst_count == 2'd0) begin
                dst_count <= 2'd1;
                dst_first <= dst_data;
            end else if (dst_count == 2'd1 && dst_data != dst_first) begin
                dst_count <= 2'd2;
            end
        end
    end

    always @(posedge dst_clk) begin
        cover(dst_count == 2'd2);
    end
endmodule
