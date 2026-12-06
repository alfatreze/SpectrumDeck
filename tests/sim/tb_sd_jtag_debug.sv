`timescale 1ns/1ps
// Dual-simulator (Verilator + Icarus 4-state) testbench for sd_jtag_debug Virtual JTAG tap.
module tb_sd_jtag_debug;
    reg         clk_pico = 1'b0;
    reg         pico_reset_n = 1'b0;
    reg  [31:0] telemetry_in = 32'h8000_0000;
    wire        pad_override_en;
    wire [15:0] pad_override_mask;

    reg         sim_tck = 1'b0;
    reg         sim_tdi = 1'b0;
    wire        sim_tdo;
    reg  [1:0]  sim_ir_in = 2'b00;
    reg         sim_cdr = 1'b0;
    reg         sim_sdr = 1'b0;
    reg         sim_udr = 1'b0;

    // Asynchronous clocks: 14 MHz clk_pico (~71.4 ns) and ~6.25 MHz TCK (160 ns).
    always #35 clk_pico = ~clk_pico;

    sd_jtag_debug dut (
        .clk_pico          (clk_pico),
        .pico_reset_n      (pico_reset_n),
        .telemetry_in      (telemetry_in),
        .pad_override_en   (pad_override_en),
        .pad_override_mask (pad_override_mask),
        .sim_tck           (sim_tck),
        .sim_tdi           (sim_tdi),
        .sim_tdo           (sim_tdo),
        .sim_ir_in         (sim_ir_in),
        .sim_cdr           (sim_cdr),
        .sim_sdr           (sim_sdr),
        .sim_udr           (sim_udr)
    );

    task automatic tck_pulse;
        begin
            #80;
            sim_tck = 1'b1;
            #80;
            sim_tck = 1'b0;
        end
    endtask

    task automatic vjtag_shift32(input [1:0] ir, input [31:0] din, output [31:0] dout);
        integer b;
        begin
            sim_ir_in = ir;
            sim_cdr = 1'b1; sim_sdr = 1'b0; sim_udr = 1'b0;
            tck_pulse();
            sim_cdr = 1'b0; sim_sdr = 1'b1;
            dout = 32'd0;
            for (b = 0; b < 32; b = b + 1) begin
                dout[b] = sim_tdo;
                sim_tdi = din[b];
                tck_pulse();
            end
            sim_sdr = 1'b0; sim_udr = 1'b1;
            tck_pulse();
            sim_udr = 1'b0;
        end
    endtask

    reg [31:0] rx;
    integer wait_i;

    initial begin
        // Hold reset cleanly, then release.
        repeat (6) @(posedge clk_pico);
        pico_reset_n = 1'b1;
        // Let periodic telemetry refresh latch initial telemetry_in.
        repeat (260) @(posedge clk_pico);

        // 1. Check ID register (IR=2'b00 -> 0x53444A31 "SDJ1").
        vjtag_shift32(2'b00, 32'd0, rx);
        if (rx !== 32'h5344_4A31) begin
            $display("FAIL: ID mismatch got=%08x expected=53444a31", rx);
            $fatal(1);
        end

        // 2. Inject Start + Select (0xC000) with override enabled (bit 16 = 1).
        vjtag_shift32(2'b01, 32'h0001_C000, rx);
        for (wait_i = 0; wait_i < 16; wait_i = wait_i + 1) @(posedge clk_pico);
        if (pad_override_en !== 1'b1 || pad_override_mask !== 16'hC000) begin
            $display("FAIL: PAD_INJECT mismatch en=%b mask=%04x", pad_override_en, pad_override_mask);
            $fatal(1);
        end

        // 3. Update live telemetry and verify readback via IR=2'b10.
        telemetry_in = 32'hA55A_C000;
        repeat (260) @(posedge clk_pico);
        vjtag_shift32(2'b10, 32'd0, rx);
        if (rx !== 32'hA55A_C000) begin
            $display("FAIL: TELEMETRY_RD mismatch got=%08x expected=a55ac000", rx);
            $fatal(1);
        end

        // 4. Release override (bit 16 = 0).
        vjtag_shift32(2'b01, 32'h0000_0000, rx);
        for (wait_i = 0; wait_i < 16; wait_i = wait_i + 1) @(posedge clk_pico);
        if (pad_override_en !== 1'b0 || pad_override_mask !== 16'h0000) begin
            $display("FAIL: PAD_RELEASE mismatch en=%b mask=%04x", pad_override_en, pad_override_mask);
            $fatal(1);
        end

        $display("SIM PASS: sd_jtag_debug ID=53444a31 PAD_INJECT=c000 TELEMETRY=a55ac000 RELEASE=0000");
        $finish;
    end
endmodule
