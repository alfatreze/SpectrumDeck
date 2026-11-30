// Internal queue, fail-closed overflow, and CDC scoreboard checks for companion_update_event_channel
reg f_prev_acc = 1'b0;
reg f_prev_ovf = 1'b0;
reg [47:0] f_acc_pkt = 48'd0;
reg [47:0] f_prev_pkt = 48'd0;
reg f_src_seq = 1'b0;
reg f_dst_seq = 1'b0;
reg [47:0] f_src_shadow_pkt = 48'd0;

always @(posedge bridge_clk or negedge bridge_reset_n) begin
    if (!bridge_reset_n) begin
        f_prev_acc <= 1'b0;
        f_prev_ovf <= 1'b0;
        f_acc_pkt <= 48'd0;
        f_prev_pkt <= 48'd0;
        f_src_seq <= 1'b0;
        f_src_shadow_pkt <= 48'd0;
    end else begin
        // Check consequences of the previous bridge_clk edge first
        if (f_prev_acc) begin
            assert(pending == 1'b1);
            assert(packet == f_acc_pkt);
        end
        if (f_prev_ovf) begin
            assert(packet == f_prev_pkt);
            assert(source_overflow == 1'b1);
        end

        // Track next pending->mailbox handshake
        if (pending && ready) begin
            assert(f_src_seq == f_dst_seq);
            f_src_seq <= ~f_src_seq;
            f_src_shadow_pkt <= packet;
        end

        // Record current bridge_clk edge decision
        f_prev_acc <= event_valid && (!pending || ready);
        f_acc_pkt  <= {event_slot, event_size};
        f_prev_ovf <= event_valid && pending && !ready;
        f_prev_pkt <= packet;
    end
end

always @(posedge cpu_clk or negedge cpu_reset_n) begin
    if (!cpu_reset_n) begin
        f_dst_seq <= 1'b0;
    end else if (update_valid) begin
        assert(f_dst_seq != f_src_seq);
        assert({update_slot, update_size} == f_src_shadow_pkt);
        if (event_take) begin
            f_dst_seq <= ~f_dst_seq;
        end
    end
end
