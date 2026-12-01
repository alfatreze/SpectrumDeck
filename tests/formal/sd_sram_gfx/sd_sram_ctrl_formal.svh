// SPDX-License-Identifier: MIT
// In-module formal properties for sd_sram_ctrl (proves P1..P4 unbounded via k-induction).
    reg f_past_valid = 1'b0;
    always @(posedge clk_56) begin
        f_past_valid <= 1'b1;
    end

    always @(*) begin
        if (!f_past_valid) begin
            assume(!reset_n);
        end
    end

    always @(posedge clk_56) begin
        if (f_past_valid && reset_n) begin
            // Hardware contract: sd_draw_engine only flips front_buf_sel when controller is idle.
            if (state != ST_IDLE) begin
                assume($stable(front_buf_sel));
            end

            // Reachable state invariants for k-induction
            assert(state <= ST_WR_HOLD);

            if (state == ST_IDLE) begin
                assert(sram_oe_n && sram_we_n && !sram_dq_oe);
            end else if (state <= ST_RD_W3) begin
                assert(!sram_oe_n && sram_we_n && !sram_dq_oe);
            end else if (state == ST_WR_SETUP) begin
                assert(sram_oe_n && sram_we_n && !sram_dq_oe && !is_front_word(front_buf_sel, sram_a));
            end else if (state <= ST_WR_P3) begin
                assert(sram_oe_n && !sram_we_n && sram_dq_oe && !is_front_word(front_buf_sel, sram_a));
            end else begin
                assert(sram_oe_n && sram_we_n && sram_dq_oe);
            end

            // P1: Hardware front-buffer write immunity
            assert(!(sram_we_n == 1'b0 && is_front_word(front_buf_sel, sram_a)));

            // P2: Zero tristate bus contention & clean WE# envelope
            assert(!(sram_oe_n == 1'b0 && sram_dq_oe == 1'b1));
            if (sram_we_n == 1'b0) begin
                assert(sram_dq_oe == 1'b1 && sram_oe_n == 1'b1);
            end

            // P3: Turnaround safety (if OE# was active on previous cycle, DQ output enable stays 0)
            if ($past(reset_n) && ($past(sram_oe_n) == 1'b0)) begin
                assert(sram_dq_oe == 1'b0);
            end

            // P4: Strict scanout priority in IDLE
            if ($past(reset_n) && ($past(state) == ST_IDLE) && $past(scan_pending)) begin
                assert((state == ST_RD_ADDR) && (active_client == CL_SCAN));
            end
        end
    end

    // Reachability covers
    always @(posedge clk_56) if (f_past_valid && reset_n) begin
        cover(scan_ack);
        cover(draw_ack && !draw_fault && ($past(state) == ST_WR_P3));
        cover(cpu_ack && !cpu_fault && ($past(state) == ST_WR_P3));
        cover(front_write_fault);
    end
