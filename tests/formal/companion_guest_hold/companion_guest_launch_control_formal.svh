// Internal safety & commit-gating invariants for companion_guest_launch_control
reg f_ctrl_past = 1'b0;
always @(posedge supervisor_clk) f_ctrl_past <= 1'b1;

always @(posedge supervisor_clk) begin
    assert(!(preparing && run_permission));
    if (!reset_n) begin
        assert(!run_permission && !guest_reset_n && !preparing);
    end
    if (!run_permission) begin
        assert(!guest_reset_n);
    end
    if (f_ctrl_past && reset_n && $past(reset_n)) begin
        if ($past(cancel || failed)) begin
            assert(!run_permission && !preparing && verified == 3'b000);
        end
        if (run_permission && !$past(run_permission)) begin
            assert($past(!cancel && !failed && !prepare));
            assert($past(preparing && commit && commit_epoch == epoch));
            assert($past(verified == 3'b111 && transport_idle));
        end
        assert(epoch == $past(epoch) || epoch == ($past(epoch) + 32'd1));
    end
end
