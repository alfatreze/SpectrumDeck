// Internal invariants inside cdc_mailbox.sv (checked on src_clk / dst_clk)
reg f_src_past = 0;
reg f_dst_past = 0;
always @(posedge src_clk or negedge src_reset_n) begin
    if (!src_reset_n) f_src_past <= 1'b0;
    else f_src_past <= 1'b1;
end
always @(posedge dst_clk or negedge dst_reset_n) begin
    if (!dst_reset_n) f_dst_past <= 1'b0;
    else f_dst_past <= 1'b1;
end

// Payload immutability on src_clk while transfer is in flight (request_toggle != acknowledge_sync[2])
always @(posedge src_clk) begin
    if (src_reset_n && f_src_past) begin
        if ($past(request_toggle != acknowledge_sync[2])) begin
            assert($past(src_ready) == 1'b0);
            assert(held_data == $past(held_data));
            assert(request_toggle == $past(request_toggle));
        end
    end
end

// Minimum capture window on dst_clk (3 sync stages + 2 settle edges)
always @(posedge dst_clk) begin
    if (dst_reset_n && f_dst_past) begin
        if (dst_valid && !$past(dst_valid)) begin
            assert($past(request_sync[2] != acknowledge_toggle));
            assert($past(settle) == 2'd2);
            assert(dst_data == held_data);
        end
    end
end
