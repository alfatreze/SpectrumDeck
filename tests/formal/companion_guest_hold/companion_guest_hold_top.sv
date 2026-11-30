// Composes real companion_guest_launch_bus + companion_guest_launch_control + reset_release
// and proves guest-hold interlock, hard_failure drop, and recovery covers.
module companion_guest_hold_top (
    input wire clk,
    input wire reset_n,
    input wire selected,
    input wire valid,
    input wire [7:0] address,
    input wire [31:0] data,
    input wire [3:0] strobes,
    input wire transport_idle,
    input wire hard_failure
);
    wire ready, error, run_permission, guest_reset_n, fault;
    wire [31:0] read_data;

    companion_guest_launch_bus dut (
        .clk(clk),
        .reset_n(reset_n),
        .guest_clk(clk),
        .selected(selected),
        .valid(valid),
        .address(address),
        .data(data),
        .strobes(strobes),
        .ready(ready),
        .read_data(read_data),
        .error(error),
        .transport_idle(transport_idle),
        .hard_failure(hard_failure),
        .run_permission(run_permission),
        .guest_reset_n(guest_reset_n),
        .fault(fault)
    );

    reg f_past_valid = 1'b0;
    reg f_seen_guest_run = 1'b0;
    always @(*) begin
        if (!f_past_valid) assume(!reset_n);
    end
    always @(posedge clk) f_past_valid <= 1'b1;

    always @(posedge clk) begin
        if (!reset_n) begin
            assert(!run_permission && !guest_reset_n);
        end
        if (!run_permission) begin
            assert(!guest_reset_n);
        end
        if (f_past_valid && reset_n && $past(reset_n) && $past(hard_failure)) begin
            assert(!run_permission);
        end

        if (guest_reset_n) f_seen_guest_run <= 1'b1;

        cover(guest_reset_n == 1'b1);
        cover(f_past_valid && f_seen_guest_run && hard_failure && !guest_reset_n);
    end
endmodule
