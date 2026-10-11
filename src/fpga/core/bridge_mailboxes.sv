// APF command capture and coherent status snapshots. Write strobe is a level:
// exactly one command per assertion, held until command_received returns high.
// A command epoch prevents previous completion flags authorizing a new transfer.
module bridge_mailboxes(
    input wire supervisor_clk, bridge_clk,
    input wire supervisor_reset_n, bridge_reset_n,
    input wire write_strobe,
    input wire [197:0] command,
    output wire command_received,
    output wire command_valid,
    output wire [197:0] bridge_command,
    input wire [53:0] bridge_status,
    output wire status_taken,
    output wire supervisor_status_valid,
    output wire [53:0] supervisor_status
);
    reg submitted;
    reg command_epoch;
    reg bridge_epoch;
    reg [54:0] previous_status;
    reg status_initialized;
    wire cmd_ready;
    wire [198:0] received_command;
    wire status_ready, status_valid;
    wire [54:0] received_status;
    wire [54:0] status_packet = {bridge_epoch, bridge_status};
    wire send_command = write_strobe && !submitted;
    wire send_status = !status_initialized || status_packet != previous_status;
    assign command_received = submitted && cmd_ready;
    assign bridge_command = received_command[197:0];
    assign status_taken = send_status && status_ready;
    // Update events are independent of commands; only target flags are epoch gated.
    assign supervisor_status = {
        received_status[53:5],
        received_status[54] == command_epoch ? received_status[4:0] : 5'b0
    };
    assign supervisor_status_valid = status_valid;
    always @(posedge supervisor_clk or negedge supervisor_reset_n) begin
        if (!supervisor_reset_n) begin
            submitted <= 0;
            command_epoch <= 0;
        end else begin
            if (!write_strobe) submitted <= 0;
            if (send_command && cmd_ready) begin
                submitted <= 1;
                command_epoch <= ~command_epoch;
            end
        end
    end
    always @(posedge bridge_clk or negedge bridge_reset_n) begin
        if (!bridge_reset_n) begin
            bridge_epoch <= 0;
            previous_status <= 0;
            status_initialized <= 0;
        end else begin
            if (command_valid) bridge_epoch <= received_command[198];
            if (status_taken) begin
                previous_status <= status_packet;
                status_initialized <= 1;
            end
        end
    end
    cdc_mailbox #(.WIDTH(199)) command_box (
        .src_clk(supervisor_clk), .src_reset_n(supervisor_reset_n),
        .src_valid(send_command), .src_ready(cmd_ready), .src_data({~command_epoch, command}),
        .dst_clk(bridge_clk), .dst_reset_n(bridge_reset_n),
        .dst_valid(command_valid), .dst_ready(1'b1), .dst_data(received_command)
    );
    cdc_mailbox #(.WIDTH(55)) status_box (
        .src_clk(bridge_clk), .src_reset_n(bridge_reset_n),
        .src_valid(send_status), .src_ready(status_ready), .src_data(status_packet),
        .dst_clk(supervisor_clk), .dst_reset_n(supervisor_reset_n),
        .dst_valid(status_valid), .dst_ready(1'b1), .dst_data(received_status)
    );
endmodule
