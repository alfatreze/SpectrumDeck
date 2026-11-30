reg f_past_valid = 0;
reg [1:0] f_high_cnt = 0;

always @(posedge clk) f_past_valid <= 1'b1;

always @(posedge clk or negedge async_reset_n) begin
    if (!async_reset_n) f_high_cnt <= 2'd0;
    else if (f_high_cnt < 2'd3) f_high_cnt <= f_high_cnt + 2'd1;
end

always @(posedge clk) begin
    assert(reset_n == release_pipe[2]);
    assert(release_pipe == 3'b000 || release_pipe == 3'b001 ||
           release_pipe == 3'b011 || release_pipe == 3'b111);

    if (!async_reset_n) begin
        assert(release_pipe == 3'b000);
        assert(reset_n == 1'b0);
    end else begin
        if (f_high_cnt < 2'd3) assert(reset_n == 1'b0);
        if (f_high_cnt == 2'd3) assert(reset_n == 1'b1);
    end

    // Inductive link between f_high_cnt and release_pipe
    assert((f_high_cnt == 2'd0) == (release_pipe == 3'b000));
    assert((f_high_cnt == 2'd1) == (release_pipe == 3'b001));
    assert((f_high_cnt == 2'd2) == (release_pipe == 3'b011));
    assert((f_high_cnt == 2'd3) == (release_pipe == 3'b111));

    cover(reset_n == 1'b1);
    cover(f_past_valid && $past(reset_n) && !reset_n);
end
