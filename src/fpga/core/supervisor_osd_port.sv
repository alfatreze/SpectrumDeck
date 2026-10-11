// SPDX-License-Identifier: MIT
// CPU-owned adapter for the existing 4096x8 / 32768x1 OSD RAM.
// PicoRV32 presents aligned word addresses even for byte loads. Read all four
// bytes; stores serialize asserted lanes. RAM address and output are registered.
module supervisor_osd_port (
    input wire clk_cpu, reset_n, request, consume,
    input wire [31:0] address, write_data,
    input wire [3:0] write_strobes,
    input wire [7:0] ram_q,
    output wire [11:0] ram_address,
    output wire [7:0] ram_data,
    output wire ram_write,
    output wire response_ready,
    output reg [31:0] response_data
);
    localparam [2:0] IDLE=0, WRITE=1, READ_ADDRESS=2, READ_OUTPUT=3,
                     READ_CAPTURE=4, DONE=5;
    reg [2:0] state;
    reg [31:0] held_address, held_data;
    reg [3:0] held_strobes;
    reg [1:0] lane;
    wire request_matches = request && address == held_address &&
        write_strobes == held_strobes &&
        (held_strobes == 0 || write_data == held_data);
    assign ram_address = {held_address[11:2],lane};
    assign ram_data = held_data[8*lane +: 8];
    assign ram_write = reset_n && request_matches && state == WRITE && held_strobes[lane];
    assign response_ready = reset_n && request_matches && state == DONE;
    always @(posedge clk_cpu) begin
        if (!reset_n) begin
            state <= IDLE; lane <= 0; held_address <= 0;
            held_data <= 0; held_strobes <= 0; response_data <= 0;
        end else if (state != IDLE && !request_matches) begin
            // Cancel publication; completed byte stores cannot be rolled back.
            state <= IDLE;
        end else case (state)
            IDLE: if (request) begin
                held_address <= address; held_data <= write_data;
                held_strobes <= write_strobes; lane <= 0;
                response_data <= 0;
                state <= write_strobes == 0 ? READ_ADDRESS : WRITE;
            end
            WRITE: if (lane == 3) state <= DONE; else lane <= lane+1'b1;
            READ_ADDRESS: state <= READ_OUTPUT;
            READ_OUTPUT: state <= READ_CAPTURE;
            READ_CAPTURE: begin
                response_data[8*lane +: 8] <= ram_q;
                if (lane == 3) state <= DONE;
                else begin lane <= lane+1'b1; state <= READ_ADDRESS; end
            end
            DONE: if (consume) state <= IDLE;
            default: state <= IDLE;
        endcase
    end
endmodule
