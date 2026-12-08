`timescale 1ns/1ps
// Dual-simulator (Verilator + Icarus 4-state) integration testbench exercising
// real picorv32 + 32 KiB M1 firmware.hex + companion_native_integration_island +
// companion_update_event_channel + companion_slot_update_router +
// core_bridge_cmd (DIRECT_BRIDGE_CMD=1) + supervisor_mmio + audio_control_cdc + APF Protocol Monitor.
module tb_supervisor_apf_system;
    // 4 realistic distinct clocks
    reg clk_sys    = 0; // 112 MHz
    reg clk_74a    = 0; // 74.25 MHz
    reg clk_pico   = 0; // 14.0 MHz
    reg audio_mclk = 0; // 12.288 MHz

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

    wire        dataslot_allcomplete;
    wire        osnotify_inmenu;
    wire        osnotify_docked;

    reg  [31:0] cont1_key = 32'h0000_0000;
    wire [15:0] cont1_key_s;

    reg  [6:0]  ctrl_inputs = 7'b1_0000_00; // is_signed=1, vol=0, mix=0
    wire [6:0]  audio_controls;
    wire        controls_valid;
    wire        audio_reset_n;

    wire        pico_reset_n;
    wire        guest_reset_n;

    reset_release supervisor_release(.clk(clk_pico), .async_reset_n(reset_n), .reset_n(pico_reset_n));
    reset_release guest_release(.clk(clk_sys), .async_reset_n(reset_n), .reset_n(guest_reset_n));

    // Integration island & bridge signals
    wire        icb_bridge_reset_n;
    wire        icb_actual_accept;
    wire [197:0] icb_actual_packet;
    wire        icb_target_idle;
    wire        icb_terminal_receipt;
    wire        icb_update_event;
    wire [15:0] icb_update_id;
    wire [31:0] icb_update_size;
    wire        target_dataslot_done;
    wire [2:0]  target_dataslot_err;

    reg icb_host_finished = 1'b0;
    always @(posedge clk_74a or negedge icb_bridge_reset_n) begin
        if (!icb_bridge_reset_n) icb_host_finished <= 1'b0;
        else if (icb_actual_accept) icb_host_finished <= 1'b0;
        else if (icb_terminal_receipt) icb_host_finished <= 1'b1;
    end

    wire        integration_selected;
    wire        integration_ready;
    wire [31:0] integration_read_data;
    wire        integration_error;
    wire        integration_configured;
    wire [31:0] integration_sampled_pad;
    wire        integration_reserved;
    wire        integration_legacy_active;
    wire        integration_busy;
    wire        integration_front_idle;
    wire        integration_native_fault;
    wire        integration_guest_fault;
    wire        integration_guest_run;
    wire        integration_guest_reset_n;
    wire        integration_bridge_strobe;
    wire [197:0] integration_bridge_packet;
    wire [31:0] integration_bridge_ticket;
    wire        integration_bridge_companion;

    assign cont1_key_s = integration_sampled_pad[15:0];

    wire        integration_update_valid;
    wire [15:0] integration_update_slot;
    wire [31:0] integration_update_size;
    wire        integration_update_overflow;
    wire        integration_native_valid;
    wire [15:0] integration_native_slot;
    wire [31:0] integration_native_size;
    wire        integration_catalog_valid;
    wire [15:0] integration_catalog_slot;
    wire [31:0] integration_catalog_size;

    // Native IOCTL FSM (matches core_top.sv lifetime & legacy_command_adapter handshake)
    reg [3:0]   ioctl_state = 4'd0;
    reg         ioctl_download = 1'b0;
    reg [31:0]  ioctl_size = 32'd0;
    reg [15:0]  ioctl_id = 16'd0;
    reg [47:0]  ioctl_addr_offset = 48'd0;
    reg         ioctl_old_download_req = 1'b0;
    reg         ioctl_complete = 1'b0;
    reg [2:0]   ioctl_error = 3'd0;
    reg         rom_loaded = 1'b0;
    reg         dataslot_ack = 1'b0;
    reg         pico_dataslot_update = 1'b0;
    reg [15:0]  pico_dataslot_id = 16'd0;
    reg [31:0]  pico_dataslot_size_l = 32'd0;
    reg [15:0]  pico_dataslot_size_u = 16'd0;

    wire [31:0] ioctl_size_req;
    wire [15:0] ioctl_addr_h_req;
    wire [31:0] ioctl_addr_l_req;
    wire [15:0] ioctl_id_req;
    wire        ioctl_download_req;
    wire        pico_ioctl_complete_ack;
    wire [7:0]  ioctl_index;

    reg         bridge_wstrb = 1'b0;
    reg         target_dataslot_read = 1'b0;
    reg         target_dataslot_read_48 = 1'b0;
    reg         target_dataslot_write = 1'b0;
    reg         target_dataslot_write_48 = 1'b0;
    reg         target_dataslot_getfile = 1'b0;
    reg         target_dataslot_openfile = 1'b0;
    reg [15:0]  target_dataslot_id = 16'd0;
    reg [31:0]  target_dataslot_slotoffset = 32'd0;
    reg [15:0]  target_dataslot_slotoffset_48 = 16'd0;
    reg [31:0]  target_dataslot_bridgeaddr = 32'd0;
    reg [31:0]  target_dataslot_length = 32'd0;
    reg [31:0]  target_buffer_param_struct = 32'd0;
    reg [31:0]  target_buffer_resp_struct = 32'd0;

    wire        o_ack_flag;
    wire        target_dataslot_ack_s;
    wire        target_dataslot_done_s;
    wire [2:0]  target_dataslot_err_s;

    always @(posedge clk_pico or negedge pico_reset_n) begin
        if (!pico_reset_n) begin
            pico_dataslot_update <= 1'b0;
            pico_dataslot_size_l <= 32'd0;
            pico_dataslot_size_u <= 16'd0;
            pico_dataslot_id <= 16'd0;
        end else begin
            if (integration_native_valid && !pico_dataslot_update) begin
                pico_dataslot_update <= 1'b1;
                pico_dataslot_size_l <= integration_native_size;
                pico_dataslot_size_u <= 16'd0;
                pico_dataslot_id <= integration_native_slot;
            end else if (dataslot_ack) begin
                pico_dataslot_update <= 1'b0;
            end
        end
    end

    always @(posedge clk_pico or negedge pico_reset_n) begin
        if (!pico_reset_n) begin
            ioctl_id <= 16'd0;
            ioctl_state <= 4'd0;
            ioctl_old_download_req <= 1'b0;
            ioctl_download <= 1'b0;
            ioctl_complete <= 1'b0;
            ioctl_error <= 3'd0;
            bridge_wstrb <= 1'b0;
            target_dataslot_read <= 1'b0;
            target_dataslot_read_48 <= 1'b0;
            target_dataslot_write <= 1'b0;
            target_dataslot_write_48 <= 1'b0;
            target_dataslot_getfile <= 1'b0;
            target_dataslot_openfile <= 1'b0;
            target_dataslot_id <= 16'd0;
            target_dataslot_slotoffset <= 32'd0;
            target_dataslot_slotoffset_48 <= 16'd0;
            target_dataslot_bridgeaddr <= 32'd0;
            target_dataslot_length <= 32'd0;
            target_buffer_param_struct <= 32'd0;
            target_buffer_resp_struct <= 32'd0;
        end else begin
            case (ioctl_state)
                4'd0: begin
                    bridge_wstrb <= 1'b0;
                    if (ioctl_download_req & ~ioctl_old_download_req) begin
                        ioctl_download <= 1'b1;
                        ioctl_error <= 3'd0;
                        ioctl_size <= ioctl_size_req;
                        ioctl_id <= ioctl_id_req;
                        ioctl_addr_offset <= {ioctl_addr_h_req, ioctl_addr_l_req};
                        if (ioctl_size_req == 0) begin
                            ioctl_download <= 1'b0;
                            ioctl_complete <= 1'b1;
                            ioctl_state <= 4'd10;
                        end else begin
                            ioctl_state <= 4'd1;
                        end
                    end
                end
                4'd1: begin
                    target_dataslot_id <= ioctl_id;
                    target_dataslot_slotoffset <= ioctl_addr_offset[31:0];
                    target_dataslot_slotoffset_48 <= ioctl_addr_offset[47:32];
                    target_dataslot_bridgeaddr <= 32'h6000_0000;
                    if (ioctl_size >= 32'd1024) begin
                        target_dataslot_length <= 32'd1024;
                        ioctl_size <= ioctl_size - 32'd1024;
                    end else begin
                        target_dataslot_length <= ioctl_size;
                        ioctl_size <= 32'd0;
                    end
                    if (ioctl_id == 16'h0200) target_dataslot_read <= 1'b1;
                    else target_dataslot_read_48 <= 1'b1;
                    bridge_wstrb <= 1'b1;
                    ioctl_state <= 4'd2;
                end
                4'd2: begin
                    if (o_ack_flag) begin
                        bridge_wstrb <= 1'b0;
                        ioctl_state <= 4'd3;
                    end
                end
                4'd3: begin
                    if (target_dataslot_ack_s || target_dataslot_done_s) begin
                        target_dataslot_read <= 1'b0;
                        target_dataslot_read_48 <= 1'b0;
                        ioctl_state <= 4'd4;
                    end
                end
                4'd4: begin
                    if (target_dataslot_done_s) begin
                        if (target_dataslot_err_s != 0) begin
                            ioctl_error <= target_dataslot_err_s;
                            ioctl_download <= 1'b0;
                            ioctl_complete <= 1'b1;
                            ioctl_state <= 4'd10;
                        end else begin
                            ioctl_addr_offset <= ioctl_addr_offset + {16'd0, target_dataslot_length};
                            if (ioctl_size == 0) begin
                                ioctl_download <= 1'b0;
                                ioctl_complete <= 1'b1;
                                ioctl_state <= 4'd10;
                            end else begin
                                ioctl_state <= 4'd1;
                            end
                        end
                    end
                end
                4'd10: begin
                    if (pico_ioctl_complete_ack) begin
                        ioctl_complete <= 1'b0;
                        ioctl_state <= 4'd0;
                    end
                end
                default: ioctl_state <= 4'd0;
            endcase
            ioctl_old_download_req <= ioctl_download_req;
        end
    end

    // PicoRV32 CPU + 32 KiB ROM/RAM + OSD + MMIO + M1 Integration Island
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
                32'h7xxx_xxxx: pico_mem_ready <= ~pico_mem_ready & pico_mem_valid;
                default:       pico_mem_ready <= 1'b0;
            endcase
        end
    end

    always @(posedge clk_pico or negedge pico_reset_n) begin
        if (!pico_reset_n) begin
            rom_loaded <= 1'b0;
            dataslot_ack <= 1'b0;
        end else if (pico_mem_wstrb != 0 && pico_mem_valid && !integration_selected) begin
            if (pico_address == 32'h4000_0018) rom_loaded <= pico_mem_wr[0];
            if (pico_address == 32'h4000_001c) dataslot_ack <= pico_mem_wr[0];
        end else begin
            dataslot_ack <= 1'b0;
        end
    end

    wire [31:0] pico_mem_rd =
        integration_selected ? integration_read_data :
        (pico_address[31:28] == 4'h0) ? pico_rom_dout :
        (pico_address[31:28] == 4'h1) ? pico_workram_dout :
        (pico_address[31:28] == 4'h3 || pico_address[31:28] == 4'h4) ? mmio_response_data :
        32'h00000000;

    wire cpu_mem_ready = integration_selected ? integration_ready : pico_mem_ready;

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
        .mem_ready(cpu_mem_ready),
        .mem_addr(pico_address),
        .mem_wdata(pico_mem_wr),
        .mem_wstrb(pico_mem_wstrb),
        .mem_rdata(pico_mem_rd)
    );

    sprom #(
        .aw(14),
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
        .WORDS(5),
        .ADDRESSES({32'h4000_0024, 32'h4000_0020, 32'h4000_001c, 32'h3000_0208, 32'h3000_00f0})
    ) mmio_response (
        .clk_sys(clk_sys),
        .clk_cpu(clk_pico),
        .reset_cpu_n(pico_reset_n),
        .request(mmio_read),
        .consume(mmio_read && pico_mem_ready),
        .address(pico_address),
        .live_words({{29'h0, ioctl_error}, {31'h0, ioctl_complete}, {31'h0, pico_dataslot_update}, 32'h0, {16'h0, cont1_key_s}}),
        .response_ready(mmio_response_ready),
        .response_data(mmio_response_data)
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

    companion_native_integration_island #(
        .NATIVE_WINDOW(24'h500000),
        .OWNER_WINDOW(24'h500001),
        .TRANSPORT_WINDOW(24'h500002),
        .GUEST_WINDOW(24'h500003),
        .BUFFER_BASE(32'h60000000),
        .CLOCK_HZ(32'd14_000_000)
    ) integration (
        .cpu_clk(clk_pico),
        .reset_n(pico_reset_n),
        .bridge_clk(clk_74a),
        .bridge_reset_n(icb_bridge_reset_n),
        .guest_clk(clk_sys),
        .cpu_address(pico_address),
        .cpu_data(pico_mem_wr),
        .cpu_strobes(pico_mem_wstrb),
        .cpu_valid(pico_mem_valid),
        .selected(integration_selected),
        .ready(integration_ready),
        .read_data(integration_read_data),
        .error(integration_error),
        .configured(integration_configured),
        .pad_word(cont1_key),
        .sampled_pad(integration_sampled_pad),
        .loader_idle(ioctl_state == 0 && !ioctl_download && !ioctl_complete && !ioctl_download_req && !ioctl_old_download_req && !integration_legacy_active),
        .loader_download(ioctl_download),
        .loader_complete(ioctl_complete),
        .loader_error(ioctl_error),
        .loader_strobe(bridge_wstrb),
        .loader_packet({target_dataslot_id, target_dataslot_slotoffset, target_dataslot_slotoffset_48,
                        target_dataslot_bridgeaddr, target_dataslot_length, target_dataslot_read,
                        target_dataslot_read_48, target_dataslot_write, target_dataslot_write_48,
                        target_dataslot_getfile, target_dataslot_openfile,
                        target_buffer_param_struct, target_buffer_resp_struct}),
        .loader_lifetime(ioctl_download_req || ioctl_state != 0 || ioctl_download || ioctl_complete),
        .loader_received(o_ack_flag),
        .loader_ack(target_dataslot_ack_s),
        .loader_done(target_dataslot_done_s),
        .loader_result_error(target_dataslot_err_s),
        .native_request(ioctl_download_req),
        .native_ack(pico_ioctl_complete_ack),
        .native_size(ioctl_size_req),
        .native_low(ioctl_addr_l_req),
        .native_high(ioctl_addr_h_req),
        .native_slot(ioctl_id_req),
        .native_index(ioctl_index),
        .reserved(integration_reserved),
        .legacy_active(integration_legacy_active),
        .busy(integration_busy),
        .front_idle(integration_front_idle),
        .native_fault(integration_native_fault),
        .guest_fault(integration_guest_fault),
        .guest_run(integration_guest_run),
        .guest_reset_n(integration_guest_reset_n),
        .bridge_strobe(integration_bridge_strobe),
        .bridge_packet(integration_bridge_packet),
        .actual_accept(icb_actual_accept),
        .actual_packet(icb_actual_packet),
        .target_idle(icb_target_idle),
        .bridge_done(target_dataslot_done),
        .bridge_error(target_dataslot_err),
        .host_finished(icb_host_finished),
        .external_fault(integration_update_overflow),
        .bridge_ticket(integration_bridge_ticket),
        .bridge_companion(integration_bridge_companion),
        .bridge_write(bridge_wr),
        .bridge_address(bridge_addr),
        .bridge_data(bridge_wr_data)
    );

    companion_update_event_channel integration_updates (
        .bridge_clk(clk_74a),
        .bridge_reset_n(icb_bridge_reset_n),
        .event_valid(icb_update_event),
        .event_slot(icb_update_id),
        .event_size(icb_update_size),
        .cpu_clk(clk_pico),
        .cpu_reset_n(pico_reset_n),
        .event_take(integration_update_valid && (integration_catalog_valid || !pico_dataslot_update)),
        .update_valid(integration_update_valid),
        .update_slot(integration_update_slot),
        .update_size(integration_update_size),
        .overflow(integration_update_overflow)
    );

    companion_slot_update_router #(
        .CATALOG_ENABLED(0),
        .CATALOG_SLOT(16'h0000)
    ) integration_slot_router (
        .update_valid(integration_update_valid),
        .update_slot(integration_update_slot),
        .update_size(integration_update_size),
        .native_valid(integration_native_valid),
        .native_slot(integration_native_slot),
        .native_size(integration_native_size),
        .catalog_valid(integration_catalog_valid),
        .catalog_slot(integration_catalog_slot),
        .catalog_size(integration_catalog_size)
    );

    core_bridge_cmd #(.DIRECT_BRIDGE_CMD(1)) icb (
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
        .dataslot_update_s(),
        .dataslot_update_id_s(),
        .dataslot_update_size_s(),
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
        .osnotify_docked(osnotify_docked),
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
        .target_dataslot_read_s(integration_bridge_packet[69]),
        .target_dataslot_read_48_s(integration_bridge_packet[68]),
        .target_dataslot_write_s(integration_bridge_packet[67]),
        .target_dataslot_write_48_s(integration_bridge_packet[66]),
        .target_dataslot_getfile_s(integration_bridge_packet[65]),
        .target_dataslot_openfile_s(integration_bridge_packet[64]),
        .target_dataslot_ack(),
        .target_dataslot_ack_s(),
        .target_dataslot_done(target_dataslot_done),
        .target_dataslot_done_s(),
        .target_dataslot_err(target_dataslot_err),
        .target_dataslot_err_s(),
        .target_dataslot_id_s(integration_bridge_packet[197:182]),
        .target_dataslot_slotoffset_s(integration_bridge_packet[181:150]),
        .target_dataslot_slotoffset_48_s(integration_bridge_packet[149:134]),
        .target_dataslot_bridgeaddr_s(integration_bridge_packet[133:102]),
        .target_dataslot_length_s(integration_bridge_packet[101:70]),
        .target_buffer_param_struct(integration_bridge_packet[63:32]),
        .target_buffer_resp_struct(integration_bridge_packet[31:0]),
        .datatable_addr(10'h0),
        .datatable_wren(1'b0),
        .datatable_data(32'h0),
        .datatable_q(),
        .i_clk_sync(clk_74a),
        .supervisor_reset_n(icb_bridge_reset_n),
        .i_write_strobe(integration_bridge_strobe),
        .i_request_flag(1'b0),
        .o_ack_flag(),
        .bridge_reset_n_out(icb_bridge_reset_n),
        .actual_accept_out(icb_actual_accept),
        .actual_packet_out(icb_actual_packet),
        .target_idle_out(icb_target_idle),
        .terminal_receipt_out(icb_terminal_receipt),
        .update_event_out(icb_update_event),
        .update_id_out(icb_update_id),
        .update_size_out(icb_update_size)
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
        .pico_mem_ready(cpu_mem_ready),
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
        if (pico_reset_n && pico_dataslot_update) begin
            seen_dataslot_update <= 1'b1;
            seen_dataslot_id <= pico_dataslot_id;
            seen_dataslot_size <= pico_dataslot_size_l;
        end
    end

    reg [31:0] resp;
    reg [31:0] rd_val;
    integer wait_cycles;
    integer rtr_tries;
    integer probe_tries;
    integer rom_tries;
    integer native_block_count;
    reg seen_rtr;
    reg seen_companion_probe;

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

        // 3. Send APF boot sequence: 00B1 (unimplemented -> 0xFFFF) -> 008F -> 0090
        send_host_cmd(16'h00B1, 32'h00000000, 32'h0, 16'hFFFF, resp);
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

        // 5. Guest Z80 must stay HELD while M1 firmware runs companion 16B transport probe (0x0181)
        if (integration_guest_reset_n !== 1'b0) begin
            $display("SIM FAIL: guest_reset_n released before launch (got=%b)", integration_guest_reset_n);
            $fatal(1);
        end

`ifndef ICARUS_4STATE
        seen_companion_probe = 1'b0;
        for (probe_tries = 0; probe_tries < 800000; probe_tries = probe_tries + 1) begin
            bridge_read_word(32'hF8001000, rd_val);
            if (rd_val === 32'h636D_0181) begin
                bridge_write(32'h60000000, 32'h03020100);
                bridge_write(32'h60000004, 32'h07060504);
                bridge_write(32'h60000008, 32'h0B0A0908);
                bridge_write(32'h6000000C, 32'h0F0E0D0C);
                bridge_write(32'hF8001000, 32'h6F6B_0000);
                seen_companion_probe = 1'b1;
                probe_tries = 900000;
            end
        end
        if (!seen_companion_probe || integration_guest_reset_n !== 1'b0) begin
            $display("SIM FAIL: missing M1 0x0181 probe (%b) guest=%b fetches=%0d addr=0x%08x target0=0x%08x cfg=%b brst=%b tidle=%b busy=%b accept=%b",
                     seen_companion_probe, integration_guest_reset_n, pico_fetch_count, pico_address, rd_val,
                     integration_configured, icb_bridge_reset_n, icb_target_idle, integration_busy, icb_actual_accept);
            $fatal(1);
        end

        // Wait for firmware to finish drawing SPECTRUMDECK M1 OSD (IO_MENU_ON=1 at 0x300000E4), then press FACE_A (0x0010)
        wait_cycles = 0;
        while (!(pico_mem_valid && |pico_mem_wstrb && pico_address == 32'h3000_00E4 && pico_mem_wr[0] == 1'b1) &&
               wait_cycles < 150000) begin
            @(posedge clk_pico);
            wait_cycles = wait_cycles + 1;
        end
        repeat (200) @(negedge clk_pico);
        if (integration_guest_reset_n !== 1'b0) begin
            $display("SIM FAIL: guest_reset_n released before FACE_A launch button");
            $fatal(1);
        end
        @(negedge clk_74a);
        cont1_key <= 32'h0000_0010;

        // 6. Service all 208 1KiB blocks (0x0180) of boot.rom until firmware releases guest_reset_n
        native_block_count = 0;
        for (rom_tries = 0; rom_tries < 150000; rom_tries = rom_tries + 1) begin
            if (integration_guest_reset_n === 1'b1) begin
                rom_tries = 300000;
            end else begin
                bridge_read_word(32'hF8001000, rd_val);
                if (rd_val === 32'h636D_0180) begin
                    bridge_write(32'hF8001000, 32'h6F6B_0000);
                    native_block_count = native_block_count + 1;
                end
            end
        end
        if (integration_guest_reset_n !== 1'b1 || native_block_count != 208 || !rom_loaded) begin
            $display("SIM FAIL: launch incomplete guest_reset_n=%b blocks=%0d rom_loaded=%b",
                     integration_guest_reset_n, native_block_count, rom_loaded);
            $fatal(1);
        end
`else
        native_block_count = 0;
`endif

        // Release FACE_A and test full controller snapshot pattern 0xA55A
        @(negedge clk_74a);
        cont1_key <= 32'h0000_A55A;

        // 7. Send post-launch 0x008A dataslot update and verify coherent delivery to clk_pico
        send_host_cmd(16'h008A, 32'h00000001, 32'h00004000, 16'h0000, resp);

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

        // 8. Update audio controls across clk_pico -> audio_mclk and verify coherent arrival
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

        // 9. Verify 0x0010 Reset Enter drops reset_n=0 & guest_reset_n=0, and 0x0011 returns HELD
        @(negedge clk_74a);
        cont1_key <= 32'h0000_0000;
        send_host_cmd(16'h0010, 32'h0, 32'h0, 16'h0000, resp);
        repeat (5) @(posedge clk_sys);
        if (reset_n !== 1'b0 || integration_guest_reset_n !== 1'b0) begin
            $display("SIM FAIL: 0x0010 Reset Enter left reset_n=%b guest=%b", reset_n, integration_guest_reset_n);
            $fatal(1);
        end
        send_host_cmd(16'h0011, 32'h0, 32'h0, 16'h0000, resp);
        repeat (5) @(posedge clk_sys);
        if (reset_n !== 1'b1 || integration_guest_reset_n !== 1'b0) begin
            $display("SIM FAIL: 0x0011 Reset Exit left reset_n=%b guest=%b", reset_n, integration_guest_reset_n);
            $fatal(1);
        end

        $display("SIM PASS: cmds=%0d fetches=%0d blocks=%0d cont1=0x%04x audio=0x%02x",
                 cmd_completed_count, pico_fetch_count, native_block_count, cont1_key_s, audio_controls);
        $finish;
    end
endmodule
