// One outstanding, acknowledged bundled-data transfer. Both resets must assert
// together; each may release on its own clock. Payload is held until the
// destination consumes it and acknowledgement has returned through three flops.
// Destination capture waits two extra edges after request synchronization.
// Matching bounded max/min path constraints are required; this is not an FIFO.
module cdc_mailbox #(parameter WIDTH = 32)(
    input wire src_clk, src_reset_n,
    input wire src_valid, output wire src_ready,
    input wire [WIDTH-1:0] src_data,
    input wire dst_clk, dst_reset_n,
    output reg dst_valid, input wire dst_ready,
    output reg [WIDTH-1:0] dst_data
);
    (* preserve *) reg [WIDTH-1:0] held_data;
    (* preserve *) reg request_toggle;
    (* preserve *) reg acknowledge_toggle;
    (* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED", preserve *)
    reg [2:0] request_sync, acknowledge_sync;
    reg [1:0] settle;
    assign src_ready = src_reset_n && (request_toggle == acknowledge_sync[2]);
    always @(posedge src_clk or negedge src_reset_n) begin
        if (!src_reset_n) begin
            held_data <= 0;
            request_toggle <= 0;
            acknowledge_sync <= 0;
        end else begin
            acknowledge_sync <= {acknowledge_sync[1:0], acknowledge_toggle};
            if (src_valid && src_ready) begin
                held_data <= src_data;
                request_toggle <= ~request_toggle;
            end
        end
    end
    always @(posedge dst_clk or negedge dst_reset_n) begin
        if (!dst_reset_n) begin
            request_sync <= 0;
            acknowledge_toggle <= 0;
            settle <= 0;
            dst_valid <= 0;
            dst_data <= 0;
        end else begin
            request_sync <= {request_sync[1:0], request_toggle};
            if (dst_valid) begin
                if (dst_ready) begin
                    dst_valid <= 0;
                    acknowledge_toggle <= request_sync[2];
                end
            end else if (request_sync[2] != acknowledge_toggle) begin
                if (settle == 2) begin
                    dst_data <= held_data;
                    dst_valid <= 1;
                    settle <= 0;
                end else settle <= settle + 1'b1;
            end else settle <= 0;
        end
    end
`ifdef FORMAL
`include "cdc_mailbox_formal.svh"
`endif
endmodule
