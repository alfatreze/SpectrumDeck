// Formal CDC & size-table commit proof for m4_save_bram (clk_74a <-> clk_pico).
module m4_save_cdc_top (
    input  wire        clk_74a,
    input  wire        pll_locked_74a,
    input  wire        dataslot_allcomplete,
    input  wire        bridge_wr,
    input  wire        bridge_rd,
    input  wire [31:0] bridge_addr,
    input  wire [31:0] bridge_wr_data,

    input  wire        clk_pico,
    input  wire        pico_reset_n,
    input  wire        pico_sel,
    input  wire        pico_ready,
    input  wire [15:0] pico_addr,
    input  wire [3:0]  pico_wstrb,
    input  wire [31:0] pico_wdata
);
    localparam [9:0]  SLOT_POS   = 10'd12;
    localparam [31:0] SAVE_BYTES = 32'd16384;

    // Realistic boot contract: PLL locks monotonically, Pico resets >=4 cycles after boot
    reg pll_seen  = 1'b0;
    reg pll_held  = 1'b0;
    reg [2:0] pico_rst_cnt = 3'd0;
    reg pico_rel_seen = 1'b0;

    always @(posedge clk_74a) begin
        if (!pll_seen) pll_seen <= 1'b1;
        if (pll_locked_74a) pll_held <= 1'b1;
    end
    always @(posedge clk_pico) begin
        if (pico_rst_cnt < 3'd4) pico_rst_cnt <= pico_rst_cnt + 3'd1;
        if (pico_reset_n) pico_rel_seen <= 1'b1;
    end
    always @(*) begin
        if (!pll_seen) assume(!pll_locked_74a && !dataslot_allcomplete);
        if (!pll_locked_74a) assume(!dataslot_allcomplete);
        if (pll_held) assume(pll_locked_74a);
        if (pico_rst_cnt < 3'd4) assume(!pico_reset_n);
        if (pico_rel_seen) assume(pico_reset_n);
        if (!pll_locked_74a) assume(!pico_reset_n);
    end

    wire [31:0] bridge_rd_data;
    wire [9:0]  datatable_addr;
    wire        datatable_wren;
    wire [31:0] datatable_data;
    wire [31:0] pico_rdata;

    m4_save_bram #(
        .SLOT_POS(SLOT_POS),
        .SAVE_BYTES(SAVE_BYTES)
    ) dut (
        .clk_74a              (clk_74a),
        .pll_locked_74a       (pll_locked_74a),
        .dataslot_allcomplete (dataslot_allcomplete),
        .bridge_wr            (bridge_wr),
        .bridge_rd            (bridge_rd),
        .bridge_addr          (bridge_addr),
        .bridge_wr_data       (bridge_wr_data),
        .bridge_rd_data       (bridge_rd_data),
        .datatable_addr       (datatable_addr),
        .datatable_wren       (datatable_wren),
        .datatable_data       (datatable_data),
        .clk_pico             (clk_pico),
        .pico_reset_n         (pico_reset_n),
        .pico_sel             (pico_sel),
        .pico_ready           (pico_ready),
        .pico_addr            (pico_addr),
        .pico_wstrb           (pico_wstrb),
        .pico_wdata           (pico_wdata),
        .pico_rdata           (pico_rdata)
    );

    // 1. clk_74a side: strict post-allcomplete size-table commit invariant (KB-001/002/255)
    reg prev_locked_74a = 1'b0;
    reg prev_allcomp_74a = 1'b0;
    reg commit_seen_74a = 1'b0;
    reg ever_committed_74a = 1'b0;

    always @(posedge clk_74a) begin
        prev_locked_74a  <= pll_locked_74a;
        prev_allcomp_74a <= dataslot_allcomplete;

        if (pll_locked_74a && dataslot_allcomplete) begin
            ever_committed_74a <= 1'b1;
        end

        if (!pll_locked_74a || !dataslot_allcomplete) begin
            commit_seen_74a <= 1'b0;
        end else if (prev_locked_74a && prev_allcomp_74a && !commit_seen_74a) begin
            commit_seen_74a <= 1'b1;
        end

        if (!prev_locked_74a || !prev_allcomp_74a) begin
            assert(!datatable_wren);
        end
        if (datatable_wren) begin
            assert(prev_locked_74a && prev_allcomp_74a && !commit_seen_74a);
            assert(datatable_addr == {SLOT_POS[8:0], 1'b1});
            assert(datatable_data == SAVE_BYTES);
        end
    end

    // 2. clk_pico side: reset gating & CDC flag safety (KB-009)
    always @(*) begin
        if (!pico_reset_n && pico_addr[14]) begin
            assert(pico_rdata == 32'd0);
        end
    end

    always @(posedge clk_pico) begin
        if (pico_reset_n && pico_addr[14]) begin
            if (pico_rdata[1]) begin
                assert(ever_committed_74a);
            end
        end
        cover(pico_reset_n && pico_sel && pico_addr[14] && pico_rdata[1:0] == 2'b11);
    end
endmodule
