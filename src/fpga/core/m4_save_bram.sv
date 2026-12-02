// Durable 16 KiB APF nonvolatile save BRAM (KB-001, KB-002, KB-004, KB-008, KB-254, KB-255).
// Port A (clk_74a) serves APF boot loads and exit-flush reads at 0x8000_0000..0x8000_3FFF with
// strict 1-word-lag pipelining (KB-008) and commits SLOT_POS byte size into the APF dataslot
// size table strictly after dataslot_allcomplete rises (KB-001/002/255).
// Port B (clk_pico) exposes byte-writable BRAM at 0x6000_0000..0x6000_3FFF and a synchronized
// status word at 0x6000_4000 ({committed, allcomplete}).
module m4_save_bram #(
    parameter [9:0]  SLOT_POS   = 10'd12,
    parameter [31:0] SAVE_BYTES = 32'd16384
) (
    input  wire        clk_74a,
    input  wire        pll_locked_74a,
    input  wire        dataslot_allcomplete,

    input  wire        bridge_wr,
    input  wire        bridge_rd,
    input  wire [31:0] bridge_addr,
    input  wire [31:0] bridge_wr_data,
    output wire [31:0] bridge_rd_data,

    output reg  [9:0]  datatable_addr = 10'd0,
    output reg         datatable_wren = 1'b0,
    output reg  [31:0] datatable_data = 32'd0,

    input  wire        clk_pico,
    input  wire        pico_reset_n,
    input  wire        pico_sel,
    input  wire        pico_ready,
    input  wire [15:0] pico_addr,
    input  wire [3:0]  pico_wstrb,
    input  wire [31:0] pico_wdata,
    output wire [31:0] pico_rdata
);

    wire bridge_sel = (bridge_addr[31:14] == 18'h20000); // 0x8000_0000..0x8000_3FFF (16 KiB)

    // Latch requested word address on bridge_rd inside clk_74a (KB-008 1-word-lag pipeline).
    reg [11:0] save_rd_addr = 12'd0;
    always @(posedge clk_74a) begin
        if (!pll_locked_74a) begin
            save_rd_addr <= 12'd0;
        end else if (bridge_rd && bridge_sel) begin
            save_rd_addr <= bridge_addr[13:2];
        end
    end

    wire [11:0] a_addr = (bridge_sel && (bridge_wr || bridge_rd)) ? bridge_addr[13:2] : save_rd_addr;
    wire        a_wr   = bridge_wr && bridge_sel;

    // 4 x 4096x8 dual-port BRAMs (16 M10K blocks on Cyclone V, 0 MLAB bits).
    // APF bridge is big-endian (byte 0 at [31:24]); PicoRV32 is little-endian (byte 0 at [7:0]).
    wire [7:0] a_din_lane0 = bridge_wr_data[31:24];
    wire [7:0] a_din_lane1 = bridge_wr_data[23:16];
    wire [7:0] a_din_lane2 = bridge_wr_data[15:8];
    wire [7:0] a_din_lane3 = bridge_wr_data[7:0];

    wire [7:0] a_dout_lane0, a_dout_lane1, a_dout_lane2, a_dout_lane3;
    wire [7:0] b_dout_lane0, b_dout_lane1, b_dout_lane2, b_dout_lane3;

    wire is_status = pico_addr[14]; // 0x6000_4000+ status register
    wire b_wr_base = pico_sel && !is_status && !pico_ready;
    wire [11:0] b_addr = pico_addr[13:2];

    bram_block_dp #(.DATA(8), .ADDR(12)) u_lane0 (
        .a_clk (clk_74a),
        .a_wr  (a_wr),
        .a_addr(a_addr),
        .a_din (a_din_lane0),
        .a_dout(a_dout_lane0),
        .b_clk (clk_pico),
        .b_wr  (b_wr_base && pico_wstrb[0]),
        .b_addr(b_addr),
        .b_din (pico_wdata[7:0]),
        .b_dout(b_dout_lane0)
    );

    bram_block_dp #(.DATA(8), .ADDR(12)) u_lane1 (
        .a_clk (clk_74a),
        .a_wr  (a_wr),
        .a_addr(a_addr),
        .a_din (a_din_lane1),
        .a_dout(a_dout_lane1),
        .b_clk (clk_pico),
        .b_wr  (b_wr_base && pico_wstrb[1]),
        .b_addr(b_addr),
        .b_din (pico_wdata[15:8]),
        .b_dout(b_dout_lane1)
    );

    bram_block_dp #(.DATA(8), .ADDR(12)) u_lane2 (
        .a_clk (clk_74a),
        .a_wr  (a_wr),
        .a_addr(a_addr),
        .a_din (a_din_lane2),
        .a_dout(a_dout_lane2),
        .b_clk (clk_pico),
        .b_wr  (b_wr_base && pico_wstrb[2]),
        .b_addr(b_addr),
        .b_din (pico_wdata[23:16]),
        .b_dout(b_dout_lane2)
    );

    bram_block_dp #(.DATA(8), .ADDR(12)) u_lane3 (
        .a_clk (clk_74a),
        .a_wr  (a_wr),
        .a_addr(a_addr),
        .a_din (a_din_lane3),
        .a_dout(a_dout_lane3),
        .b_clk (clk_pico),
        .b_wr  (b_wr_base && pico_wstrb[3]),
        .b_addr(b_addr),
        .b_din (pico_wdata[31:24]),
        .b_dout(b_dout_lane3)
    );

    assign bridge_rd_data = {a_dout_lane0, a_dout_lane1, a_dout_lane2, a_dout_lane3};

    // Commit flush size for SLOT_POS (word 2*SLOT_POS + 1) strictly after dataslot_allcomplete (KB-001/002/255).
    // Reset only on !pll_locked_74a so boot-time APF dataslot_allcomplete pulses (while reset_n==0) are captured.
    reg datatable_committed = 1'b0;
    always @(posedge clk_74a) begin
        if (!pll_locked_74a) begin
            datatable_wren      <= 1'b0;
            datatable_addr      <= 10'd0;
            datatable_data      <= 32'd0;
            datatable_committed <= 1'b0;
        end else begin
            datatable_wren <= 1'b0;
            if (!dataslot_allcomplete) begin
                datatable_committed <= 1'b0;
            end else if (!datatable_committed) begin
                datatable_wren      <= 1'b1;
                datatable_addr      <= {SLOT_POS[8:0], 1'b1};
                datatable_data      <= SAVE_BYTES;
                datatable_committed <= 1'b1;
            end
        end
    end

    // KB-009 compliant 1-bit CDC from clk_74a into clk_pico for status visibility.
    wire allcomplete_pico_raw;
    wire committed_pico_raw;
    synch_3 #(.WIDTH(1)) u_sync_allcomplete (
        .i   (dataslot_allcomplete),
        .o   (allcomplete_pico_raw),
        .clk (clk_pico),
        .rise(),
        .fall()
    );
    synch_3 #(.WIDTH(1)) u_sync_committed (
        .i   (datatable_committed),
        .o   (committed_pico_raw),
        .clk (clk_pico),
        .rise(),
        .fall()
    );

    wire allcomplete_pico = pico_reset_n ? allcomplete_pico_raw : 1'b0;
    wire committed_pico   = pico_reset_n ? committed_pico_raw : 1'b0;

    assign pico_rdata = is_status
        ? {30'd0, committed_pico, allcomplete_pico}
        : {b_dout_lane3, b_dout_lane2, b_dout_lane1, b_dout_lane0};

endmodule
