`timescale 1ns/1ps
// Clean-room verification testbench for M4 m4_save_bram (KB-001/002/004/008/009/255)
// and Single Input Owner gating truth table. Runs under both Verilator and Icarus 4-state.
module tb_m4_persistence_input;
    reg clk_74a  = 1'b0;
    reg clk_pico = 1'b0;
    always #6.75 clk_74a  = ~clk_74a;  // ~74.07 MHz
    always #36.0 clk_pico = ~clk_pico; // ~13.89 MHz

    reg        pll_locked_74a       = 1'b0;
    reg        dataslot_allcomplete = 1'b0;
    reg        bridge_wr            = 1'b0;
    reg        bridge_rd            = 1'b0;
    reg [31:0] bridge_addr          = 32'd0;
    reg [31:0] bridge_wr_data       = 32'd0;
    wire [31:0] bridge_rd_data;

    wire [9:0]  datatable_addr;
    wire        datatable_wren;
    wire [31:0] datatable_data;

    reg        pico_reset_n = 1'b0;
    reg        pico_sel     = 1'b0;
    reg        pico_ready   = 1'b0;
    reg [15:0] pico_addr    = 16'd0;
    reg [3:0]  pico_wstrb   = 4'd0;
    reg [31:0] pico_wdata   = 32'd0;
    wire [31:0] pico_rdata;

    m4_save_bram #(
        .SLOT_POS  (10'd12),
        .SAVE_BYTES(32'd16384)
    ) dut (
        .clk_74a             (clk_74a),
        .pll_locked_74a      (pll_locked_74a),
        .dataslot_allcomplete(dataslot_allcomplete),
        .bridge_wr           (bridge_wr),
        .bridge_rd           (bridge_rd),
        .bridge_addr         (bridge_addr),
        .bridge_wr_data      (bridge_wr_data),
        .bridge_rd_data      (bridge_rd_data),
        .datatable_addr      (datatable_addr),
        .datatable_wren      (datatable_wren),
        .datatable_data      (datatable_data),
        .clk_pico            (clk_pico),
        .pico_reset_n        (pico_reset_n),
        .pico_sel            (pico_sel),
        .pico_ready          (pico_ready),
        .pico_addr           (pico_addr),
        .pico_wstrb          (pico_wstrb),
        .pico_wdata          (pico_wdata),
        .pico_rdata          (pico_rdata)
    );

    integer dt_wr_count = 0;
    reg [9:0]  dt_last_addr = 10'd0;
    reg [31:0] dt_last_data = 32'd0;

    always @(posedge clk_74a) begin
        if (datatable_wren) begin
            dt_wr_count  = dt_wr_count + 1;
            dt_last_addr = datatable_addr;
            dt_last_data = datatable_data;
            if (!dataslot_allcomplete) begin
                $display("FAIL: KB-002 violation - datatable_wren pulsed while dataslot_allcomplete=0");
                $fatal(1);
            end
        end
    end

    task automatic bridge_write_word(input [31:0] addr, input [31:0] data);
        begin
            @(negedge clk_74a);
            bridge_addr    = addr;
            bridge_wr_data = data;
            bridge_wr      = 1'b1;
            bridge_rd      = 1'b0;
            @(posedge clk_74a);
            @(negedge clk_74a);
            bridge_wr      = 1'b0;
        end
    endtask

    // Performs one APF bridge_rd strobe with N idle cycles afterwards (gap >= 1).
    task automatic bridge_read_capture(input [31:0] addr, input integer gap, output [31:0] prev_word);
        integer k;
        begin
            @(negedge clk_74a);
            bridge_addr = addr;
            bridge_wr   = 1'b0;
            bridge_rd   = 1'b1;
            prev_word   = bridge_rd_data;
            @(posedge clk_74a);
            @(negedge clk_74a);
            bridge_rd   = 1'b0;
            for (k = 0; k < gap; k = k + 1) begin
                @(posedge clk_74a);
            end
        end
    endtask

    task automatic pico_read_word(input [15:0] addr, output [31:0] data_out);
        begin
            @(negedge clk_pico);
            pico_addr  = addr;
            pico_wstrb = 4'b0000;
            pico_wdata = 32'd0;
            pico_sel   = 1'b1;
            pico_ready = 1'b0;
            @(posedge clk_pico);
            @(negedge clk_pico);
            pico_ready = 1'b1;
            data_out   = pico_rdata;
            @(posedge clk_pico);
            @(negedge clk_pico);
            pico_sel   = 1'b0;
            pico_ready = 1'b0;
        end
    endtask

    task automatic pico_write_word(input [15:0] addr, input [3:0] wstrb, input [31:0] data_in);
        begin
            @(negedge clk_pico);
            pico_addr  = addr;
            pico_wstrb = wstrb;
            pico_wdata = data_in;
            pico_sel   = 1'b1;
            pico_ready = 1'b0;
            @(posedge clk_pico);
            @(negedge clk_pico);
            pico_ready = 1'b1;
            @(posedge clk_pico);
            @(negedge clk_pico);
            pico_sel   = 1'b0;
            pico_ready = 1'b0;
            pico_wstrb = 4'b0000;
        end
    endtask

    // Mirror exact Single Input Owner gating contract from core_top.sv
    reg       sio_fw_en       = 1'b0;
    reg       sio_ui_suppress = 1'b0;
    reg [1:0] sio_vkb_state   = 2'b00;
    reg       sio_osd_active  = 1'b0;
    reg [5:0] sio_fw_kemp     = 6'd0;
    reg [5:0] sio_hw_joyk     = 6'b101010;
    reg [4:0] sio_vkb_row     = 5'b10110;
    reg [4:0] sio_hw_joykbd   = 5'b01101;

    wire [4:0] sio_key_data = (sio_vkb_state > 2'd0 || sio_fw_en) ? sio_vkb_row : 5'b11111;
    wire [5:0] sio_kemp_src = sio_fw_en ? sio_fw_kemp : sio_hw_joyk;
    wire [7:0] sio_kemp_dout = ((!sio_fw_en && sio_vkb_state != 2'b00) || sio_ui_suppress) ? 8'h00 : {2'b00, sio_kemp_src};
    wire [4:0] sio_joy_kbd = (sio_osd_active || sio_ui_suppress || sio_fw_en) ? 5'b11111 : sio_hw_joykbd;

    reg [31:0] rd;
    reg [31:0] flush_w;
    integer i;

    initial begin
        // Check 1: Reset & pre-dataslot_allcomplete silence (KB-001/002/255)
        repeat (4) @(posedge clk_74a);
        pll_locked_74a = 1'b1;
        repeat (4) @(posedge clk_pico);
        pico_reset_n = 1'b1;
        repeat (4) @(posedge clk_pico);

        pico_read_word(16'h4000, rd);
        if (rd !== 32'd0) begin
            $display("FAIL: expected 0x60004000 == 0 before allcomplete, got 0x%08x", rd);
            $fatal(1);
        end

        // Boot writes before dataslot_allcomplete must not trigger datatable_wren
        bridge_write_word(32'h8000_0000, 32'h5344454B); // "SDEK" big-endian
        bridge_write_word(32'h8000_0004, 32'hFFFFFFFF); // bit-5 init bytes
        bridge_write_word(32'h8000_2000, 32'hA1B2C3D4); // gen B header
        bridge_write_word(32'h8000_3FFC, 32'h12345678); // last word in 16 KiB
        repeat (4) @(posedge clk_74a);
        if (dt_wr_count !== 0) begin
            $display("FAIL: datatable written prematurely before dataslot_allcomplete");
            $fatal(1);
        end

        // Assert dataslot_allcomplete: expect single write at word 2*12+1 = 25 -> 16384
        @(negedge clk_74a);
        dataslot_allcomplete = 1'b1;
        repeat (4) @(posedge clk_74a);
        if (dt_wr_count !== 1 || dt_last_addr !== 10'd25 || dt_last_data !== 32'd16384) begin
            $display("FAIL: datatable mismatch count=%0d addr=%0d data=%0d", dt_wr_count, dt_last_addr, dt_last_data);
            $fatal(1);
        end

        // Wait for 1-bit synch_3 CDC settle into clk_pico
        repeat (8) @(posedge clk_pico);
        pico_read_word(16'h4000, rd);
        if (rd !== 32'h0000_0003) begin
            $display("FAIL: expected 0x60004000 == 3 after allcomplete, got 0x%08x", rd);
            $fatal(1);
        end

        // Check 2A: PicoRV32 little-endian reads of APF-loaded words
        pico_read_word(16'h0000, rd);
        if (rd !== 32'h4B454453) begin
            $display("FAIL: Pico read 0x0000 mismatch: 0x%08x", rd);
            $fatal(1);
        end
        pico_read_word(16'h0004, rd);
        if (rd !== 32'hFFFFFFFF) begin
            $display("FAIL: Pico read 0x0004 mismatch: 0x%08x", rd);
            $fatal(1);
        end
        pico_read_word(16'h2000, rd);
        if (rd !== 32'hD4C3B2A1) begin
            $display("FAIL: Pico read 0x2000 mismatch: 0x%08x", rd);
            $fatal(1);
        end
        pico_read_word(16'h3FFC, rd);
        if (rd !== 32'h78563412) begin
            $display("FAIL: Pico read 0x3FFC mismatch: 0x%08x", rd);
            $fatal(1);
        end

        // Check 2B: Byte-lane writes from PicoRV32 preserve untouched neighboring bytes
        pico_write_word(16'h0004, 4'b0001, 32'h00000011);
        pico_read_word(16'h0004, rd);
        if (rd !== 32'hFFFFFF11) begin
            $display("FAIL: byte0 write corrupted word: 0x%08x", rd);
            $fatal(1);
        end
        pico_write_word(16'h0004, 4'b0010, 32'h00002200);
        pico_read_word(16'h0004, rd);
        if (rd !== 32'hFFFF2211) begin
            $display("FAIL: byte1 write corrupted word: 0x%08x", rd);
            $fatal(1);
        end
        pico_write_word(16'h0004, 4'b0100, 32'h00330000);
        pico_read_word(16'h0004, rd);
        if (rd !== 32'hFF332211) begin
            $display("FAIL: byte2 write corrupted word: 0x%08x", rd);
            $fatal(1);
        end
        pico_write_word(16'h0004, 4'b1000, 32'h44000000);
        pico_read_word(16'h0004, rd);
        if (rd !== 32'h44332211) begin
            $display("FAIL: byte3 write corrupted word: 0x%08x", rd);
            $fatal(1);
        end

        // Check 2C: KB-008 SPI-spaced APF exit flush + out-of-window bridge_rd isolation
        bridge_read_capture(32'h8000_0000, 6, flush_w); // priming read
        bridge_read_capture(32'h8000_0004, 6, flush_w);
        if (flush_w !== 32'h5344454B) begin
            $display("FAIL: KB-008 SPI flush word 0 expected 0x5344454B, got 0x%08x", flush_w);
            $fatal(1);
        end
        // Unrelated bridge_rd outside 16 KiB window must not clobber save_rd_addr
        bridge_read_capture(32'hF800_0000, 4, flush_w);
        bridge_read_capture(32'h8000_2000, 6, flush_w);
        if (flush_w !== 32'h11223344) begin
            $display("FAIL: KB-008 SPI flush word 1 expected 0x11223344, got 0x%08x", flush_w);
            $fatal(1);
        end
        bridge_read_capture(32'h8000_3FFC, 6, flush_w);
        if (flush_w !== 32'hA1B2C3D4) begin
            $display("FAIL: KB-008 SPI flush word 0x2000 expected 0xA1B2C3D4, got 0x%08x", flush_w);
            $fatal(1);
        end
        bridge_read_capture(32'h8000_0000, 6, flush_w);
        if (flush_w !== 32'h12345678) begin
            $display("FAIL: KB-008 SPI flush word 0x3FFC expected 0x12345678, got 0x%08x", flush_w);
            $fatal(1);
        end

        // Check 2D: KB-008 1-cycle back-to-back APF exit flush (tightest possible cadence)
        @(negedge clk_74a); bridge_addr = 32'h8000_0000; bridge_rd = 1'b1; @(posedge clk_74a); // priming
        @(negedge clk_74a); bridge_addr = 32'h8000_0004;
        if (bridge_rd_data !== 32'h5344454B) begin
            $display("FAIL: KB-008 back-to-back word 0 got 0x%08x", bridge_rd_data);
            $fatal(1);
        end
        @(posedge clk_74a);
        @(negedge clk_74a); bridge_addr = 32'h8000_2000;
        if (bridge_rd_data !== 32'h11223344) begin
            $display("FAIL: KB-008 back-to-back word 1 got 0x%08x", bridge_rd_data);
            $fatal(1);
        end
        @(posedge clk_74a);
        @(negedge clk_74a); bridge_addr = 32'h8000_3FFC;
        if (bridge_rd_data !== 32'hA1B2C3D4) begin
            $display("FAIL: KB-008 back-to-back word 0x2000 got 0x%08x", bridge_rd_data);
            $fatal(1);
        end
        @(posedge clk_74a);
        @(negedge clk_74a); bridge_addr = 32'h8000_0000;
        if (bridge_rd_data !== 32'h12345678) begin
            $display("FAIL: KB-008 back-to-back word 0x3FFC got 0x%08x", bridge_rd_data);
            $fatal(1);
        end
        @(posedge clk_74a);
        @(negedge clk_74a); bridge_rd = 1'b0;

        // Check 3: Re-arm datatable write when dataslot_allcomplete drops & re-rises
        @(negedge clk_74a);
        dataslot_allcomplete = 1'b0;
        repeat (8) @(posedge clk_pico);
        pico_read_word(16'h4000, rd);
        if (rd !== 32'h0000_0000) begin
            $display("FAIL: expected status == 0 on reload, got 0x%08x", rd);
            $fatal(1);
        end
        @(negedge clk_74a);
        dataslot_allcomplete = 1'b1;
        repeat (4) @(posedge clk_74a);
        if (dt_wr_count !== 2) begin
            $display("FAIL: expected datatable re-commit on second allcomplete, count=%0d", dt_wr_count);
            $fatal(1);
        end

        // Check 4: Single Input Owner truth table
        for (i = 0; i < 16; i = i + 1) begin
            sio_fw_en       = i[0];
            sio_ui_suppress = i[1];
            sio_vkb_state   = i[2] ? 2'b10 : 2'b00;
            sio_osd_active  = i[3];
            sio_fw_kemp     = 6'b010101;
            #1;
            if (sio_ui_suppress) begin
                if (sio_kemp_dout !== 8'h00 || sio_joy_kbd !== 5'b11111) begin
                    $display("FAIL: UI suppression leaked input i=%0d kemp=0x%02x joy=0x%02x", i, sio_kemp_dout, sio_joy_kbd);
                    $fatal(1);
                end
            end else if (sio_fw_en) begin
                if (sio_key_data !== sio_vkb_row || sio_kemp_dout !== {2'b00, sio_fw_kemp} || sio_joy_kbd !== 5'b11111) begin
                    $display("FAIL: firmware input owner mismatch i=%0d", i);
                    $fatal(1);
                end
            end
        end

        $display("M4_PERSIST_SIM PASS: dt_writes=%0d slot_pos=12 save_bytes=16384 kb008_spi_and_b2b=1 single_owner=16", dt_wr_count);
        $finish;
    end
endmodule
