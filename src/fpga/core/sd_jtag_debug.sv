// Optional compile-time Virtual JTAG debug tap (ENABLE_JTAG_DEBUG=1 only; zero logic when 0).
// Exposes 2-bit Virtual IR + 32-bit Virtual DR over Intel sld_virtual_jtag (KB-246):
//   IR=2'b00 (ID):           returns 32'h5344_4A31 ("SDJ1") to verify bit order & link.
//   IR=2'b01 (PAD_INJECT):   shifts {pad_en (bit 16), pad_mask[15:0]} into clk_pico via 1-bit synch_3 toggle CDC.
//   IR=2'b10 (TELEMETRY_RD): captures live 32-bit hardware telemetry snapshot on virtual_state_cdr.
//   IR=2'b11 (BYPASS):       1-bit pass-through (recommended for unmapped IR values, KB-246).
module sd_jtag_debug (
    input  wire        clk_pico,
    input  wire        pico_reset_n,
    input  wire [31:0] telemetry_in,
    output reg         pad_override_en   = 1'b0,
    output reg  [15:0] pad_override_mask = 16'd0
`ifdef SIMULATION
    ,
    input  wire        sim_tck,
    input  wire        sim_tdi,
    output wire        sim_tdo,
    input  wire [1:0]  sim_ir_in,
    input  wire        sim_cdr,
    input  wire        sim_sdr,
    input  wire        sim_udr
`endif
);
    localparam [31:0] MAGIC_ID = 32'h5344_4A31; // "SDJ1"

    wire       tck;
    wire       tdi;
    wire       tdo;
    wire [1:0] ir_in;
    wire       cdr;
    wire       sdr;
    wire       udr;

`ifdef SIMULATION
    assign tck     = sim_tck;
    assign tdi     = sim_tdi;
    assign sim_tdo = tdo;
    assign ir_in   = sim_ir_in;
    assign cdr     = sim_cdr;
    assign sdr     = sim_sdr;
    assign udr     = sim_udr;
`else
    sld_virtual_jtag #(
        .sld_auto_instance_index("YES"),
        .sld_instance_index(0),
        .sld_ir_width(2),
        .sld_sim_action(""),
        .sld_sim_n_scan(0),
        .sld_sim_total_length(0)
    ) u_vjtag (
        .tdi                 (tdi),
        .tdo                 (tdo),
        .ir_in               (ir_in),
        .ir_out              (2'b00),
        .virtual_state_cdr   (cdr),
        .virtual_state_sdr   (sdr),
        .virtual_state_e1dr  (),
        .virtual_state_pdr   (),
        .virtual_state_e2dr  (),
        .virtual_state_udr   (udr),
        .virtual_state_cir   (),
        .virtual_state_uir   (),
        .tck                 (tck)
    );
`endif

    // ---- TCK domain shift & command registers ----
    reg [31:0] dr_shift       = 32'd0;
    reg        bypass_reg     = 1'b0;
    reg        pad_en_tck     = 1'b0;
    reg [15:0] pad_mask_tck   = 16'd0;
    reg        pad_toggle_tck = 1'b0;

    // Telemetry snapshot synchronized into TCK via 1-bit toggle handshake from clk_pico.
    reg        tel_req_tck = 1'b0;
    reg [31:0] tel_hold_pico = 32'd0;

    assign tdo = (ir_in == 2'b11) ? bypass_reg : dr_shift[0];

    always @(posedge tck) begin
        if (cdr) begin
            case (ir_in)
                2'b00: dr_shift <= MAGIC_ID;
                2'b01: dr_shift <= {15'd0, pad_en_tck, pad_mask_tck};
                2'b10: begin
                    dr_shift    <= tel_hold_pico;
                    tel_req_tck <= ~tel_req_tck;
                end
                default: bypass_reg <= 1'b0;
            endcase
        end else if (sdr) begin
            if (ir_in == 2'b11) begin
                bypass_reg <= tdi;
            end else begin
                dr_shift <= {tdi, dr_shift[31:1]};
            end
        end else if (udr) begin
            if (ir_in == 2'b01) begin
                pad_en_tck     <= dr_shift[16];
                pad_mask_tck   <= dr_shift[15:0];
                pad_toggle_tck <= ~pad_toggle_tck;
            end
        end
    end

    // ---- CDC: TCK -> clk_pico (strictly 1-bit synch_3 toggles, KB-009) ----
    wire pad_toggle_pico;
    wire tel_req_pico;

    synch_3 u_pad_toggle_sync (
        .i(pad_toggle_tck),
        .o(pad_toggle_pico),
        .clk(clk_pico),
        .rise(),
        .fall()
    );
    synch_3 u_tel_req_sync (
        .i(tel_req_tck),
        .o(tel_req_pico),
        .clk(clk_pico),
        .rise(),
        .fall()
    );

    reg pad_toggle_d   = 1'b0;
    reg tel_req_d      = 1'b0;
    reg [7:0] tel_refresh_cnt = 8'd0;

    always @(posedge clk_pico or negedge pico_reset_n) begin
        if (!pico_reset_n) begin
            pad_toggle_d      <= 1'b0;
            tel_req_d         <= 1'b0;
            pad_override_en   <= 1'b0;
            pad_override_mask <= 16'd0;
            tel_hold_pico     <= 32'd0;
            tel_refresh_cnt   <= 8'd0;
        end else begin
            pad_toggle_d <= pad_toggle_pico;
            tel_req_d    <= tel_req_pico;
            tel_refresh_cnt <= tel_refresh_cnt + 8'd1;

            if (pad_toggle_pico != pad_toggle_d) begin
                pad_override_en   <= pad_en_tck;
                pad_override_mask <= pad_mask_tck;
            end

            // Refresh held telemetry periodically and on every TCK request so first capture is live.
            if (tel_req_pico != tel_req_d || tel_refresh_cnt == 8'd0) begin
                tel_hold_pico <= telemetry_in;
            end
        end
    end
endmodule
