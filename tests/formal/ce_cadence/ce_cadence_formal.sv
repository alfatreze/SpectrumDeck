// Mirrors src/fpga/core/core_top.sv (lines 350-441) clock-enable generator
// and src/fpga/core/T80/T80pa.vhd (lines 108, 145-175) CEN_pol/CEN polarity FSM.
module ce_cadence_formal (
    input wire clk_sys,
    input wire reset_n,
    input wire tape_active,
    input wire status_6,
    input wire [2:0] status_24_22,
    input wire ram_ready,
    input wire pause,
    input wire pause_z80_req,
    input wire wait_n,
    input wire ce_cpu_sp,
    input wire ce_cpu_sn
);
    reg f_past_valid = 0;
    always @(posedge clk_sys) f_past_valid <= 1'b1;

    reg [5:0] counter = 0;
    reg cpu_en = 1;
    reg ce_cpu_tp = 0;
    reg ce_cpu_tn = 0;
    reg ce_tape = 0;
    reg ce_wd1793 = 0;
    reg ce_u765 = 0;
    reg [4:0] turbo = 5'b11111;
    reg [1:0] timeout = 0;
    reg pause_z80 = 0;
    reg cen_pol = 0;

    wire [4:0] turbo_req =
`ifdef MUTANT_ALLOW_TURBO_ZERO
        (tape_active & ~status_6) ? 5'b00000 :
`else
        (tape_active & ~status_6) ? 5'b00001 :
`endif
        (status_24_22 == 3'b001)  ? 5'b01111 :
        (status_24_22 == 3'b010)  ? 5'b00111 :
        (status_24_22 == 3'b011)  ? 5'b00011 :
        (status_24_22 == 3'b100)  ? 5'b00001 : 5'b11111;

    wire cpu_p = ~&turbo ? ce_cpu_tp : ce_cpu_sp;
    wire cpu_n = ~&turbo ? ce_cpu_tn : ce_cpu_sn;
    wire ce_cpu_p = cpu_en & cpu_p;
    wire ce_cpu_n = cpu_en & cpu_n;

    wire cen_p = ce_cpu_p | pause_z80;
    wire cen_n = ce_cpu_n & ~pause_z80;
`ifdef MUTANT_NO_CEN_POL
    wire t80_cen = cen_p;
`else
    wire t80_cen = cen_p & ~cen_pol;
`endif
    // When RESET_n == 0, T80/T80pa registers are held in reset (not CEN-enabled).
    wire t80_active_cen = t80_cen & reset_n;

    // Assume ULA ce_cpu_sp/ce_cpu_sn are mutually exclusive and never fire back-to-back.
    // (In ula.sv:363-364, both are gated by ce_7mn which pulses once per 16 clk_sys cycles.)
    reg prev_sp = 0, prev_sn = 0;
    always @(posedge clk_sys) begin
        prev_sp <= ce_cpu_sp;
        prev_sn <= ce_cpu_sn;
    end
    always @(*) begin
        assume(!(ce_cpu_sp && ce_cpu_sn));
        assume(!(ce_cpu_sp && prev_sp));
        assume(!(ce_cpu_sn && prev_sn));
    end

    always @(posedge clk_sys) begin
        counter   <= counter + 1'd1;
        ce_cpu_tp <= !(counter & turbo);
        ce_tape   <= !(counter & turbo) & cpu_en;
        ce_wd1793 <= !(counter & turbo) & cpu_en;
        ce_u765   <= !(counter & turbo) & cpu_en;
        ce_cpu_tn <= !((counter & turbo) ^ turbo ^ turbo[4:1]);

        if (cpu_n) begin
            if (timeout) timeout <= timeout + 1'd1;
            if (turbo != turbo_req) begin
                cpu_en  <= 0;
                timeout <= 1;
                turbo   <= turbo_req;
            end else if (!cpu_en & !timeout & ram_ready) begin
                cpu_en  <= ~pause;
            end else if (!turbo[4:2] & !ram_ready) begin
                cpu_en  <= 0;
            end else if (!turbo[4:3] & !ram_ready & tape_active) begin
                cpu_en  <= 0;
            end else if (cpu_en & pause) begin
                cpu_en  <= 0;
            end
        end

        if (ce_cpu_p) pause_z80 <= pause_z80_req;

        if (!reset_n) begin
            cen_pol <= 1'b0;
        end else if (cen_p && !cen_pol) begin
            cen_pol <= 1'b1;
        end else if (cen_n && cen_pol) begin
            cen_pol <= ~wait_n;
        end
    end

    // Inductive state invariants + 2-cycle spacing proofs
    always @(posedge clk_sys) begin
        assert(turbo == 5'b11111 || turbo == 5'b01111 || turbo == 5'b00111 ||
               turbo == 5'b00011 || turbo == 5'b00001);
        assert(turbo[0] == 1'b1);
        // When any peripheral CE or ce_cpu_tp fired, counter had bit 0 == 0 at sample time,
        // meaning counter[0] is now 1 on this cycle.
        if (ce_cpu_tp || ce_tape || ce_wd1793 || ce_u765) assert(counter[0] == 1'b1);

        if (f_past_valid) begin
            assert(!(ce_tape && $past(ce_tape)));
            assert(!(ce_wd1793 && $past(ce_wd1793)));
            assert(!(ce_u765 && $past(ce_u765)));
            assert(!(ce_cpu_tp && $past(ce_cpu_tp)));
            assert(!(t80_active_cen && $past(t80_active_cen)));
            if ($past(pause_z80) && pause_z80 && $past(reset_n) && reset_n && $past(cen_pol))
                assert(!t80_active_cen);
        end

        cover(f_past_valid && turbo == 5'b00001 && ce_cpu_tp && $past(ce_cpu_tn));
        cover(pause_z80 == 1'b1 && cen_pol == 1'b1);
    end
endmodule
