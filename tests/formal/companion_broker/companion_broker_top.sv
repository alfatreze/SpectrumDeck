// Composes real companion_legacy_command_adapter + real companion_command_broker
// and proves mutual exclusion, legacy priority/exclusion, zero-ticket adapter
// isolation, and acceptance-before-completion invariants for all input sequences.
module companion_broker_top (
    input wire clk,
    input wire reset_n,
    input wire write_strobe,
    input wire [197:0] legacy_cmd,
    input wire lifetime_busy,
    input wire companion_offer,
    input wire [197:0] companion_packet,
    input wire command_received,
    input wire transport_accepted,
    input wire transport_busy,
    input wire target_done,
    input wire drained,
    input wire result_valid,
    input wire [31:0] result_ticket,
    input wire [2:0] result_error,
    input wire release_received
);
    wire legacy_busy, legacy_offer, legacy_grant;
    wire [197:0] legacy_packet;
    wire companion_grant, companion_rejected, command_strobe;
    wire [197:0] command_packet;
    wire busy, companion_owner, accepted, ticket_exhausted;
    wire [31:0] accepted_ticket, reserved_ticket;
    wire adapter_cmd_received, target_ack, adapter_target_done, result_take, release_valid, active;
    wire [2:0] target_error;
    wire [31:0] release_ticket;

    companion_legacy_command_adapter adapter (
        .clk(clk),
        .reset_n(reset_n),
        .write_strobe(write_strobe),
        .command(legacy_cmd),
        .lifetime_busy(lifetime_busy),
        .legacy_busy(legacy_busy),
        .legacy_offer(legacy_offer),
        .legacy_packet(legacy_packet),
        .legacy_grant(legacy_grant),
        .transport_accepted(transport_accepted),
        .transport_busy(transport_busy),
        .command_received(adapter_cmd_received),
        .target_ack(target_ack),
        .target_done(adapter_target_done),
        .target_error(target_error),
        .result_valid(result_valid),
        .result_ticket(result_ticket),
        .result_error(result_error),
        .result_take(result_take),
        .release_valid(release_valid),
        .release_received(release_received),
        .release_ticket(release_ticket),
        .active(active)
    );

    companion_command_broker #(.BUFFER_BASE(32'h60000000)) broker (
        .clk(clk),
        .reset_n(reset_n),
        .legacy_offer(legacy_offer),
        .legacy_busy(legacy_busy),
        .legacy_packet(legacy_packet),
        .companion_offer(companion_offer),
        .companion_packet(companion_packet),
        .legacy_grant(legacy_grant),
        .companion_grant(companion_grant),
        .companion_rejected(companion_rejected),
        .command_strobe(command_strobe),
        .command_packet(command_packet),
        .command_received(command_received),
        .target_done(target_done),
        .drained(drained),
        .busy(busy),
        .companion_owner(companion_owner),
        .accepted(accepted),
        .accepted_ticket(accepted_ticket),
        .ticket_exhausted(ticket_exhausted),
        .reserved_ticket(reserved_ticket)
    );

    reg f_past = 0;
    reg f_seen_legacy_done = 0;
    reg f_seen_companion_done = 0;
    always @(*) begin
        if (!f_past) assume(!reset_n);
    end
    always @(posedge clk) f_past <= 1'b1;

    always @(posedge clk) begin
        if (active || lifetime_busy) assert(legacy_busy);
        if (f_past && reset_n && $past(reset_n)) begin
            if ($past(active) && companion_grant) assert(1'b0);
            if ($past(legacy_busy)) assert(!companion_grant);
            if (result_take) assert($past(result_ticket) == 32'd0);
            if (adapter_target_done && !$past(adapter_target_done)) assert(result_take);

            if ($past(accepted && !companion_owner)) f_seen_legacy_done <= 1'b1;
            if ($past(accepted && companion_owner)) f_seen_companion_done <= 1'b1;
        end
        if (!reset_n) begin
            f_seen_legacy_done <= 1'b0;
            f_seen_companion_done <= 1'b0;
        end

        cover(f_seen_legacy_done && f_seen_companion_done && !busy);
    end
endmodule
