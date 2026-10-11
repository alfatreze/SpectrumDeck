// One transfer start services only the requested disk slot. Related-clock
// supervisor inputs remain subject to ordinary setup/hold timing.
module sector_request_port(
    input wire clk_sys, reset_n,
    input wire [1:0] disk_read,
    input wire download_request,
    input wire [15:0] requested_slot,
    input wire complete_ack,
    input wire [7:0] transfer_index,
    output reg [1:0] pending, disk_ack
);
    reg [1:0] previous_read;
    reg previous_download, previous_complete;
    always @(posedge clk_sys) begin
        if (!reset_n) begin
            pending <= 0; disk_ack <= 0;
            previous_read <= 0; previous_download <= 0; previous_complete <= 0;
        end else begin
            previous_read <= disk_read;
            previous_download <= download_request;
            previous_complete <= complete_ack;
            pending <= pending | (disk_read & ~previous_read);
            // Keep other pending channels intact. A high download level is
            // not a new transaction, and non-disk slots cannot service disks.
            if (download_request && !previous_download && disk_ack == 0) begin
                if (requested_slot == 16'd1 && pending[0]) begin
                    pending[0] <= 0; disk_ack[0] <= 1;
                end else if (requested_slot == 16'd3 && pending[1]) begin
                    pending[1] <= 0; disk_ack[1] <= 1;
                end
            end
            if (complete_ack && !previous_complete) begin
                if (transfer_index[1:0] == 2'd1) disk_ack[0] <= 0;
                if (transfer_index[1:0] == 2'd3) disk_ack[1] <= 0;
            end
        end
    end
endmodule
