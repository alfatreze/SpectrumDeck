// Minimal behavioral stub for VHDL tzxplayer when simulating tape.sv in Verilog-only sims.
module tzxplayer #(parameter TZX_MS = 3500) (
    input        clk,
    input        ce,
    output reg   tzx_req = 1'b0,
    input        tzx_ack,
    output reg   loop_start = 1'b0,
    output reg   loop_next = 1'b0,
    output reg   stop = 1'b0,
    output reg   stop48k = 1'b0,
    input        restart_tape,
    input  [7:0] host_tap_in,
    output reg   cass_read = 1'b0,
    input        cass_motor
);
    wire _unused = &{1'b0, clk, ce, tzx_ack, restart_tape, host_tap_in, cass_motor, TZX_MS[0]};
endmodule
