// Reusable APF Protocol Compliance Monitor encoding hardware-validated KB rules:
// - KB-001 / KB-255: datatable writes at 0xF8002000..0xF80020FF must be stored and readable
// - KB-008: buffered/primed bridge reads must return exact expected slot words
// - Host 3-stage handshake: 0x434D ('CM') commands must retire with 0x4F4B ('OK')
// - 4-state X-hygiene (under ICARUS_4STATE): zero X/Z on reset-released control & CDC buses
module apf_protocol_monitor (
    input wire        clk_74a,
    input wire        clk_pico,
    input wire        audio_mclk,
    input wire        reset_n,
    input wire        pico_reset_n,
    input wire        audio_reset_n,
    input wire        bridge_endian_little,
    input wire [31:0] bridge_addr,
    input wire        bridge_rd,
    input wire [31:0] bridge_rd_data,
    input wire        bridge_wr,
    input wire [31:0] bridge_wr_data,
    input wire        pico_mem_valid,
    input wire [31:0] pico_address,
    input wire        pico_mem_ready,
    input wire [6:0]  audio_controls,
    input wire        controls_valid,
    input wire        expect_datatable_check,
    input wire [7:0]  expect_datatable_word_idx,
    input wire [31:0] expect_datatable_value,
    output reg [31:0] cmd_completed_count,
    output reg [31:0] pico_fetch_count
);
    reg [31:0] shadow_datatable [0:255];
    reg        shadow_written   [0:255];
    reg        cmd_in_flight;
    reg [15:0] cmd_active_id;

    integer idx;
    initial begin
        cmd_completed_count = 0;
        pico_fetch_count = 0;
        cmd_in_flight = 0;
        cmd_active_id = 0;
        for (idx = 0; idx < 256; idx = idx + 1) begin
            shadow_datatable[idx] = 32'h0;
            shadow_written[idx] = 1'b0;
        end
    end

    // Track APF bridge writes & 3-stage host command handshake on clk_74a
    always @(posedge clk_74a) begin
        if (bridge_wr) begin
            if ((bridge_addr & 32'hFF00FF00) == 32'hF8002000) begin
                shadow_datatable[bridge_addr[9:2]] <= bridge_wr_data;
                shadow_written[bridge_addr[9:2]] <= 1'b1;
            end
            if (bridge_addr == 32'hF8000000 && bridge_wr_data[31:16] == 16'h434D) begin
                if (cmd_in_flight) begin
                    $display("APF_MONITOR FAIL: overlapping host command 0x%04x while 0x%04x in flight",
                             bridge_wr_data[15:0], cmd_active_id);
                    $fatal(1);
                end
                cmd_in_flight <= 1'b1;
                cmd_active_id <= bridge_wr_data[15:0];
            end
        end

        if (cmd_in_flight && bridge_rd && bridge_addr == 32'hF8000000) begin
            if (bridge_rd_data[31:16] == 16'h4F4B) begin
                cmd_in_flight <= 1'b0;
                cmd_completed_count <= cmd_completed_count + 32'd1;
            end
        end

        if (expect_datatable_check) begin
            if (!shadow_written[expect_datatable_word_idx]) begin
                $display("APF_MONITOR FAIL: KB-001/255 check on unwritten datatable word %0d",
                         expect_datatable_word_idx);
                $fatal(1);
            end
            if (bridge_rd_data !== shadow_datatable[expect_datatable_word_idx] ||
                bridge_rd_data !== expect_datatable_value) begin
                $display("APF_MONITOR FAIL: KB-008 datatable word %0d mismatch got=0x%08x shadow=0x%08x expect=0x%08x",
                         expect_datatable_word_idx, bridge_rd_data,
                         shadow_datatable[expect_datatable_word_idx], expect_datatable_value);
                $fatal(1);
            end
        end
    end

    // Track PicoRV32 fetches & 4-state hygiene in clk_pico domain
    always @(posedge clk_pico) begin
`ifdef ICARUS_4STATE
        if (pico_reset_n === 1'b1) begin
            if (^pico_mem_valid === 1'bx || ^pico_mem_ready === 1'bx ||
                (pico_mem_valid && ^pico_address === 1'bx)) begin
                $display("APF_MONITOR FAIL: X detected on PicoRV32 bus after reset release");
                $fatal(1);
            end
        end
`endif
        if (pico_reset_n && pico_mem_valid && pico_mem_ready && pico_address[31:28] == 4'h0) begin
            pico_fetch_count <= pico_fetch_count + 32'd1;
        end
    end

    // Track 4-state hygiene in audio_mclk domain
    always @(posedge audio_mclk) begin
`ifdef ICARUS_4STATE
        if (audio_reset_n === 1'b1) begin
            if (^controls_valid === 1'bx || (controls_valid && ^audio_controls === 1'bx)) begin
                $display("APF_MONITOR FAIL: X detected on audio_control_cdc output");
                $fatal(1);
            end
        end
`endif
    end
endmodule
