// Environment assumptions & router invariants for companion_update_event_channel +
// companion_slot_update_router across unconstrained asynchronous bridge_clk and cpu_clk.
module companion_slot_router_top (
    input wire bridge_clk,
    input wire bridge_reset_n,
    input wire event_valid,
    input wire [15:0] event_slot,
    input wire [31:0] event_size,
    input wire cpu_clk,
    input wire cpu_reset_n,
    input wire event_take
);
    localparam [15:0] CATALOG_SLOT = 16'h0100;

    // Joint reset contract: both assert low initially and release monotonically 0 -> 1
    reg bridge_rst_seen = 1'b0;
    reg cpu_rst_seen = 1'b0;
    reg bridge_released = 1'b0;
    reg cpu_released = 1'b0;

    always @(posedge bridge_clk) begin
        if (!bridge_rst_seen) bridge_rst_seen <= 1'b1;
        if (bridge_reset_n) bridge_released <= 1'b1;
    end
    always @(posedge cpu_clk) begin
        if (!cpu_rst_seen) cpu_rst_seen <= 1'b1;
        if (cpu_reset_n) cpu_released <= 1'b1;
    end
    always @(*) begin
        if (!bridge_rst_seen) assume(!bridge_reset_n);
        if (!cpu_rst_seen) assume(!cpu_reset_n);
        if (bridge_rst_seen && cpu_rst_seen) assume(bridge_reset_n || !cpu_reset_n);
        assume(bridge_reset_n == 1'b1 || cpu_reset_n == 1'b1 || (!bridge_reset_n && !cpu_reset_n));
        if (bridge_released) assume(bridge_reset_n);
        if (cpu_released) assume(cpu_reset_n);
    end

    wire update_valid;
    wire [15:0] update_slot;
    wire [31:0] update_size;
    wire overflow;

    companion_update_event_channel dut_ch (
        .bridge_clk(bridge_clk),
        .bridge_reset_n(bridge_reset_n),
        .event_valid(event_valid),
        .event_slot(event_slot),
        .event_size(event_size),
        .cpu_clk(cpu_clk),
        .cpu_reset_n(cpu_reset_n),
        .event_take(event_take),
        .update_valid(update_valid),
        .update_slot(update_slot),
        .update_size(update_size),
        .overflow(overflow)
    );

    wire native_valid, catalog_valid;
    wire [15:0] native_slot, catalog_slot;
    wire [31:0] native_size, catalog_size;

    companion_slot_update_router #(
        .CATALOG_ENABLED(1),
        .CATALOG_SLOT(CATALOG_SLOT)
    ) dut_router (
        .update_valid(update_valid),
        .update_slot(update_slot),
        .update_size(update_size),
        .native_valid(native_valid),
        .native_slot(native_slot),
        .native_size(native_size),
        .catalog_valid(catalog_valid),
        .catalog_slot(catalog_slot),
        .catalog_size(catalog_size)
    );

    reg saw_cat = 1'b0;
    reg saw_nat = 1'b0;

    always @(posedge cpu_clk or negedge cpu_reset_n) begin
        if (!cpu_reset_n) begin
            saw_cat <= 1'b0;
            saw_nat <= 1'b0;
        end else begin
            // Strict router exclusion & catalog withholding invariants
            assert(!(native_valid && catalog_valid));
            if (!update_valid) begin
                assert(!native_valid && !catalog_valid);
                assert(native_slot == 16'b0 && native_size == 32'b0);
                assert(catalog_slot == 16'b0 && catalog_size == 32'b0);
            end
            if (catalog_valid) begin
                assert(update_valid && update_slot == CATALOG_SLOT);
                assert(catalog_slot == CATALOG_SLOT && catalog_size == update_size);
                assert(!native_valid && native_slot == 16'b0 && native_size == 32'b0);
                saw_cat <= 1'b1;
            end
            if (native_valid) begin
                assert(update_valid && update_slot != CATALOG_SLOT);
                assert(native_slot == update_slot && native_size == update_size);
                assert(!catalog_valid && catalog_slot == 16'b0 && catalog_size == 32'b0);
                saw_nat <= 1'b1;
            end
        end
    end

    always @(posedge cpu_clk) begin
        cover(catalog_valid);
        cover(native_valid);
        cover(saw_cat && saw_nat);
        cover(overflow == 1'b1);
    end
endmodule
