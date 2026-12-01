`timescale 1ns/1ps
// Dual-simulator (Verilator + Icarus 4-state) integration testbench exercising
// real picorv32 + 32 KiB compiled firmware.hex + core_bridge_cmd + reset_release +
// supervisor_mmio + controller_snapshot + audio_control_cdc + APF Protocol Monitor.
module tb_supervisor_apf_system;
    // 4 realistic distinct clocks
    reg clk_sys    = 0; // 112 MHz (~8.928 ns -> half=4.464ns; use integer ns: 4ns / 125MHz-approx or scaled ps)
    reg clk_74a    = 0; // 74.25 MHz (half ~6.734ns)
    reg clk_pico   = 0; // 14.0 MHz  (half ~35.714ns)
    reg audio_mclk = 0; // 12.288 MHz (half ~40.690ns)

    always #4  clk_sys    = ~clk_sys;
    always #7  clk_74a    = ~clk_74a;
    always #36 clk_pico   = ~clk_pico;
    always #41 audio_mclk = ~audio_mclk;

    reg         pll_core_locked = 1'b0;
    reg         bridge_endian_little = 1'b0;
    reg  [31:0] bridge_addr = 32'h0;
    reg         bridge_rd = 1'b0;
    wire [31:0] bridge_rd_data;
    reg         bridge_wr = 1'b0;
    reg  [31:0] bridge_wr_data = 32'h0;
    wire        reset_n;

    wire        dataslot_update_s;
    wire [15:0] dataslot_update_id_s;
    wire [31:0] dataslot_update_size_s;
    wire        dataslot_allcomplete;
    wire        osnotify_inmenu;

    reg  [15:0] cont1_key = 16'h0000;
    wire [15:0] cont1_key_s;

    reg  [6:0]  ctrl_inputs = 7'b1_0000_00; // is_signed=1, vol=0, mix=0
    wire [6:0]  audio_controls;
    wire        controls_valid;
    wire        audio_reset_n;

    wire        pico_reset_n;
    wire        guest_reset_n;
    wire        controller_reset_n;

    reset_release supervisor_release(.clk(clk_pico), .async_reset_n(reset_n), .reset_n(pico_reset_n));
    reset_release guest_release(.clk(clk_sys), .async_reset_n(reset_n), .reset_n(guest_reset_n));
    reset_release controller_release(.clk(clk_74a), .async_reset_n(reset_n), .reset_n(controller_reset_n));

    reg         pico_mem_ready = 1'b0;
    wire        pico_mem_valid;
    wire        pico_mem_instr;
    wire [31:0] pico_address;
    wire [31:0] pico_mem_wr;
    wire [3:0]  pico_mem_wstrb;
    wire [31:0] pico_rom_dout;
    wire [31:0] pico_workram_dout;

    wire        mmio_read = pico_mem_valid && !pico_mem_wstrb &&
                            (pico_address[31:28] == 4'h3 || pico_address[31:28] == 4'h4);
    wire        mmio_response_ready;
    wire [31:0] mmio_response_data;

    always @(posedge clk_pico) begin
        if (~pico_reset_n) pico_mem_ready <= 1'b0;
        else begin
            casex (pico_address)
                32'h0xxx_xxxx: pico_mem_ready <= ~pico_mem_ready & pico_mem_valid;
                32'h1xxx_xxxx: pico_mem_ready <= ~pico_mem_ready & pico_mem_valid;
                32'h2xxx_xxxx: pico_mem_ready <= ~pico_mem_ready & pico_mem_valid;
                32'h3xxx_xxxx: pico_mem_ready <= ~pico_mem_ready & pico_mem_valid & (!mmio_read || mmio_response_ready);
                32'h4xxx_xxxx: pico_mem_ready <= ~pico_mem_ready & pico_mem_valid & (!mmio_read || mmio_response_ready);
                default:       pico_mem_ready <= ~pico_mem_ready & pico_mem_valid;
            endcase
        end
    end

    wire [31:0] pico_mem_rd =
        (pico_address[31:28] == 4'h0) ? pico_rom_dout :
        (pico_address[31:28] == 4'h1) ? pico_workram_dout :
        (pico_address[31:28] == 4'h3 || pico_address[31:28] == 4'h4) ? mmio_response_data :
        32'h00000000;

    picorv32 #(
        .COMPRESSED_ISA(1),
        .ENABLE_IRQ(1),
        .ENABLE_MUL(1),
        .ENABLE_DIV(1)
    ) u_cpu (
        .clk(clk_pico),
        .resetn(pico_reset_n),
        .mem_valid(pico_mem_valid),
        .mem_instr(pico_mem_instr),
        .mem_ready(pico_mem_ready),
        .mem_addr(pico_address),
        .mem_wdata(pico_mem_wr),
        .mem_wstrb(pico_mem_wstrb),
        .mem_rdata(pico_mem_rd)
    );

    sprom #(
        .aw(13),
        .dw(32),
        .MEM_INIT_FILE("firmware.hex")
    ) pico_rom (
        .clk(clk_pico),
        .rst(~pico_reset_n),
        .ce(pico_mem_valid && pico_address[31:28] == 4'h0),
        .oe(1'b1),
        .addr(pico_address[31:2]),
        .dout(pico_rom_dout)
    );

    genvar gi;
    generate
        for (gi = 0; gi < 4; gi = gi + 1) begin : picoram
            spram #(.aw(13), .dw(8)) pico_ram (
                .clk(clk_pico),
                .rst(~pico_reset_n),
                .ce(pico_mem_valid && pico_address[31:28] == 4'h1),
                .oe(1'b1),
                .addr(pico_address[31:2]),
                .dout(pico_workram_dout[(gi+1)*8-1:gi*8]),
                .di(pico_mem_wr[(gi+1)*8-1:gi*8]),
                .we(pico_mem_wstrb[gi])
            );
        end
    endgenerate

    reg [31:0] sys_counter = 32'd0;
    always @(posedge clk_sys) sys_counter <= sys_counter + 32'd1;

    supervisor_mmio #(
        .WORDS(2),
        .ADDRESSES({32'h3000_0004, 32'h3000_0000})
    ) mmio_response (
        .clk_sys(clk_sys),
        .clk_cpu(clk_pico),
        .reset_cpu_n(pico_reset_n),
        .request(mmio_read),
        .consume(mmio_read && pico_mem_ready),
        .address(pico_address),
        .live_words({sys_counter, {16'h0, cont1_key_s}}),
        .response_ready(mmio_response_ready),
        .response_data(mmio_response_data)
    );

    controller_snapshot controller_input (
        .src_clk(clk_74a),
        .src_reset_n(controller_reset_n),
        .buttons(cont1_key),
        .dst_clk(clk_pico),
        .dst_reset_n(pico_reset_n),
        .sampled_buttons(cont1_key_s)
    );

    audio_control_cdc audio_crossing (
        .control_clk(clk_pico),
        .audio_clk(audio_mclk),
        .async_reset_n(pll_core_locked && reset_n),
        .controls(ctrl_inputs),
        .audio_controls(audio_controls),
        .controls_valid(controls_valid),
        .audio_reset_n(audio_reset_n)
    );

    core_bridge_cmd icb (
        .clk(clk_74a),
        .reset_n(reset_n),
        .bridge_endian_little(bridge_endian_little),
        .bridge_addr(bridge_addr),
        .bridge_rd(bridge_rd),
        .bridge_rd_data(bridge_rd_data),
        .bridge_wr(bridge_wr),
        .bridge_wr_data(bridge_wr_data),
        .status_boot_done(pll_core_locked),
        .status_setup_done(pll_core_locked),
        .status_running(reset_n),
        .dataslot_requestread(),
        .dataslot_requestread_id(),
        .dataslot_requestread_ack(1'b1),
        .dataslot_requestread_ok(1'b1),
        .dataslot_requestwrite(),
        .dataslot_requestwrite_id(),
        .dataslot_requestwrite_size(),
        .dataslot_requestwrite_ack(1'b1),
        .dataslot_requestwrite_ok(1'b1),
        .dataslot_update(),
        .dataslot_update_id(),
        .dataslot_update_size(),
        .dataslot_update_s(dataslot_update_s),
        .dataslot_update_id_s(dataslot_update_id_s),
        .dataslot_update_size_s(dataslot_update_size_s),
        .dataslot_allcomplete(dataslot_allcomplete),
        .rtc_epoch_seconds(),
        .rtc_date_bcd(),
        .rtc_time_bcd(),
        .rtc_valid(),
        .savestate_supported(1'b0),
        .savestate_addr(32'h0),
        .savestate_size(32'h0),
        .savestate_maxloadsize(32'h0),
        .osnotify_inmenu(osnotify_inmenu),
        .savestate_start(),
        .savestate_start_ack(1'b0),
        .savestate_start_busy(1'b0),
        .savestate_start_ok(1'b0),
        .savestate_start_err(1'b0),
        .savestate_load(),
        .savestate_load_ack(1'b0),
        .savestate_load_busy(1'b0),
        .savestate_load_ok(1'b0),
        .savestate_load_err(1'b0),
        .target_dataslot_read_s(1'b0),
        .target_dataslot_read_48_s(1'b0),
        .target_dataslot_write_s(1'b0),
        .target_dataslot_write_48_s(1'b0),
        .target_dataslot_getfile_s(1'b0),
        .target_dataslot_openfile_s(1'b0),
        .target_dataslot_ack(),
        .target_dataslot_ack_s(),
        .target_dataslot_done(),
        .target_dataslot_done_s(),
        .target_dataslot_err(),
        .target_dataslot_err_s(),
        .target_dataslot_id_s(16'h0),
        .target_dataslot_slotoffset_s(32'h0),
        .target_dataslot_slotoffset_48_s(16'h0),
        .target_dataslot_bridgeaddr_s(32'h0),
        .target_dataslot_length_s(32'h0),
        .target_buffer_param_struct(32'h0),
        .target_buffer_resp_struct(32'h0),
        .datatable_addr(10'h0),
        .datatable_wren(1'b0),
        .datatable_data(32'h0),
        .datatable_q(),
        .i_clk_sync(clk_pico),
        .supervisor_reset_n(pico_reset_n),
        .i_write_strobe(1'b0),
        .i_request_flag(1'b0),
        .o_ack_flag()
    );

    reg        expect_dt_check = 1'b0;
    reg [7:0]  expect_dt_idx = 8'h0;
    reg [31:0] expect_dt_val = 32'h0;
    wire [31:0] cmd_completed_count;
    wire [31:0] pico_fetch_count;

    apf_protocol_monitor monitor (
        .clk_74a(clk_74a),
        .clk_pico(clk_pico),
        .audio_mclk(audio_mclk),
        .reset_n(reset_n),
        .pico_reset_n(pico_reset_n),
        .audio_reset_n(audio_reset_n),
        .bridge_endian_little(bridge_endian_little),
        .bridge_addr(bridge_addr),
        .bridge_rd(bridge_rd),
        .bridge_rd_data(bridge_rd_data),
        .bridge_wr(bridge_wr),
        .bridge_wr_data(bridge_wr_data),
        .pico_mem_valid(pico_mem_valid),
        .pico_address(pico_address),
        .pico_mem_ready(pico_mem_ready),
        .audio_controls(audio_controls),
        .controls_valid(controls_valid),
        .expect_datatable_check(expect_dt_check),
        .expect_datatable_word_idx(expect_dt_idx),
        .expect_datatable_value(expect_dt_val),
        .cmd_completed_count(cmd_completed_count),
        .pico_fetch_count(pico_fetch_count)
    );

    // Drive all clk_74a inputs on negedge clk_74a to avoid Verilator/Icarus delta-cycle races.
    task automatic bridge_write(input [31:0] addr, input [31:0] data);
        begin
            @(negedge clk_74a);
            bridge_addr <= addr;
            bridge_wr_data <= data;
            bridge_wr <= 1'b1;
            @(negedge clk_74a);
            bridge_wr <= 1'b0;
            // Extra cycle for mf_datatable registered write settle
            @(negedge clk_74a);
        end
    endtask

    // Registered-memory + buffered APF read: prime address, wait 4 clocks for b_datatable_addr -> ram -> q_b -> bridge_rd_data_out.
    task automatic bridge_read_word(input [31:0] addr, output [31:0] val);
        begin
            @(negedge clk_74a);
            bridge_addr <= addr;
            bridge_rd <= 1'b1;
            repeat (4) @(negedge clk_74a);
            val = bridge_rd_data;
            bridge_rd <= 1'b0;
        end
    endtask

    task automatic send_host_cmd(input [15:0] cmd, input [31:0] p0, input [31:0] p1,
                                 input [15:0] expect_result, output [31:0] resp);
        reg [31:0] status_word;
        integer tries;
        begin
            bridge_write(32'hF8000020, p0);
            bridge_write(32'hF8000024, p1);
            bridge_write(32'hF8000000, {16'h434D, cmd});
            status_word = 32'h0;
            for (tries = 0; tries < 20; tries = tries + 1) begin
                bridge_read_word(32'hF8000000, status_word);
                if (status_word[31:16] == 16'h4F4B) tries = 100;
            end
            if (status_word[31:16] !== 16'h4F4B || status_word[15:0] !== expect_result) begin
                $display("SIM FAIL: host cmd 0x%04x expected 0x4F4B%04x got=0x%08x",
                         cmd, expect_result, status_word);
                $fatal(1);
            end
            bridge_read_word(32'hF8000040, resp);
        end
    endtask

    reg        seen_dataslot_update = 1'b0;
    reg [15:0] seen_dataslot_id = 16'h0;
    reg [31:0] seen_dataslot_size = 32'h0;
    always @(posedge clk_pico) begin
        if (pico_reset_n && dataslot_update_s) begin
            seen_dataslot_update <= 1'b1;
            seen_dataslot_id <= dataslot_update_id_s;
            seen_dataslot_size <= dataslot_update_size_s;
        end
    end

    reg [31:0] resp;
    reg [31:0] rd_val;
    integer wait_cycles;
    integer rtr_tries;
    reg seen_rtr;

    initial begin
        // Wait 5 clk_74a edges then assert PLL lock
        repeat (5) @(negedge clk_74a);
        pll_core_locked = 1'b1;
        repeat (6) @(negedge clk_74a);

        // 1. Poll 0x0000 Request Status (status_boot_done=1, status_setup_done=1 -> 3 idle)
        send_host_cmd(16'h0000, 32'h0, 32'h0, 16'h0003, resp);

        // 2. Write datatable slot 0 id=0x0001 and size=0x00004000 at 0xF8002000 / 0xF8002004
`ifdef MUTANT_WRONG_BASE
        bridge_write(32'hF8000020, 32'h00000001);
        bridge_write(32'hF8000024, 32'h00004000);
`else
        bridge_write(32'hF8002000, 32'h00000001);
        bridge_write(32'hF8002004, 32'h00004000);
`endif

        // 3. Send APF boot sequence: 00B1 (unimplemented -> 0xFFFF) -> 008A -> 008F -> 0090
        send_host_cmd(16'h00B1, 32'h00000000, 32'h0, 16'hFFFF, resp);
        send_host_cmd(16'h008A, 32'h00000001, 32'h00004000, 16'h0000, resp);
        send_host_cmd(16'h008F, 32'h0, 32'h0, 16'h0000, resp);
        send_host_cmd(16'h0090, 32'h67000000, 32'h20261130, 16'h0000, resp);

        // 3b. Wait for target command 0x0140 (Ready to Run) BEFORE sending 0x0011 Reset Exit
        seen_rtr = 1'b0;
        rd_val = 32'h0;
        for (rtr_tries = 0; rtr_tries < 30; rtr_tries = rtr_tries + 1) begin
            bridge_read_word(32'hF8001000, rd_val);
            if (rd_val === 32'h636D_0140) begin
                seen_rtr = 1'b1;
                rtr_tries = 100;
            end
        end
        if (!seen_rtr) begin
            $display("SIM FAIL: missing APF 0x0140 Ready-to-Run (target_0=0x%08x)", rd_val);
            $fatal(1);
        end
        bridge_write(32'hF8001000, 32'h6F6B_0000);

        // 3c. Only AFTER 0x0140 acknowledge, send 0x0011 Reset Exit
        send_host_cmd(16'h0011, 32'h0, 32'h0, 16'h0000, resp);

        // 4. Verify datatable readback via APF Protocol Monitor (KB-008 + KB-001/255)
        bridge_read_word(32'hF8002000, rd_val);
        @(negedge clk_74a);
        expect_dt_idx <= 8'd0;
        expect_dt_val <= 32'h00000001;
        expect_dt_check <= 1'b1;
        @(negedge clk_74a);
        expect_dt_check <= 1'b0;

        bridge_read_word(32'hF8002004, rd_val);
        @(negedge clk_74a);
        expect_dt_idx <= 8'd1;
        expect_dt_val <= 32'h00004000;
        expect_dt_check <= 1'b1;
        @(negedge clk_74a);
        expect_dt_check <= 1'b0;

        // 5. Exercise controller_snapshot (clk_74a -> clk_pico)
        @(negedge clk_74a);
        cont1_key <= 16'hA55A;

        // 6. Wait for PicoRV32 reset release, dataslot update, instruction fetches, and audio CDC
        wait_cycles = 0;
        while ((pico_fetch_count < 32'd150 || cont1_key_s !== 16'hA55A || !controls_valid ||
                audio_controls !== 7'b1_0000_00 || !seen_dataslot_update) && wait_cycles < 2000) begin
            @(negedge clk_pico);
            wait_cycles = wait_cycles + 1;
        end
        if (pico_fetch_count < 32'd150 || cont1_key_s !== 16'hA55A || !controls_valid ||
            audio_controls !== 7'b1_0000_00 || !seen_dataslot_update ||
            seen_dataslot_id !== 16'h0001 || seen_dataslot_size !== 32'h00004000) begin
            $display("SIM FAIL: fetches=%0d cont1_key_s=0x%04x audio_valid=%b audio_ctrl=0x%02x ds=%b id=0x%04x sz=0x%08x",
                     pico_fetch_count, cont1_key_s, controls_valid, audio_controls,
                     seen_dataslot_update, seen_dataslot_id, seen_dataslot_size);
            $fatal(1);
        end

        // 7. Update audio controls across clk_pico -> audio_mclk and verify coherent arrival
        @(negedge clk_pico);
        ctrl_inputs <= 7'b1_0000_11; // mix = 2'b11
        wait_cycles = 0;
        while (audio_controls !== 7'b1_0000_11 && wait_cycles < 100) begin
            @(negedge audio_mclk);
            wait_cycles = wait_cycles + 1;
        end
        if (audio_controls !== 7'b1_0000_11) begin
            $display("SIM FAIL: audio_control_cdc mix update did not arrive (got 0x%02x)", audio_controls);
            $fatal(1);
        end

        // 8. Verify 0x0010 Reset Enter drops reset_n=0 and 0x0011 Reset Exit restores reset_n=1
        send_host_cmd(16'h0010, 32'h0, 32'h0, 16'h0000, resp);
        if (reset_n !== 1'b0) begin
            $display("SIM FAIL: 0x0010 Reset Enter left reset_n=%b", reset_n);
            $fatal(1);
        end
        send_host_cmd(16'h0011, 32'h0, 32'h0, 16'h0000, resp);
        if (reset_n !== 1'b1) begin
            $display("SIM FAIL: 0x0011 Reset Exit left reset_n=%b", reset_n);
            $fatal(1);
        end

        $display("SIM PASS: cmds=%0d fetches=%0d cont1=0x%04x audio=0x%02x",
                 cmd_completed_count, pico_fetch_count, cont1_key_s, audio_controls);
        $finish;
    end
endmodule
