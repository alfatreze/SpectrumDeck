reg f_past_valid = 0;
always @(posedge clk) f_past_valid <= 1'b1;

always @(posedge clk) begin
    if (f_past_valid) begin
        assert(state <= DRAIN);
        assert(!(legacy_grant && companion_grant));
        assert(command_strobe == (state == SEND));
        assert(ticket_exhausted == (ticket_counter == 32'hffffffff));
        assert(busy == (state != IDLE));
        if (state == IDLE) assert(!companion_owner);
        if (busy && companion_owner) assert(reserved_ticket != 32'd0);
        if (busy && !companion_owner) assert(reserved_ticket == 32'd0);
        if (legacy_grant) assert(state == PREPARE && !companion_owner);
        if (companion_grant) assert(state == PREPARE && companion_owner);
        if (accepted) assert(state == ACTIVE);
    end

    if (f_past_valid && reset_n && $past(reset_n)) begin
        if ($past(state) == IDLE && companion_grant) begin
            assert(!$past(legacy_offer));
            assert(!$past(legacy_busy));
            assert($past(descriptor_ok) && !$past(ticket_exhausted));
        end
        if ($past(state) == PREPARE && state == SEND) begin
            assert(!$past(command_received));
        end
        if ($past(state) == SEND && state == ACTIVE) begin
            assert($past(command_received));
            assert(accepted);
        end
    end
end
