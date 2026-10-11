`timescale 1ns/1ps
module tb_sprom;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst = 0, ce = 0, oe = 0;
    reg [7:0] addr = 0;
    wire [31:0] old_data, new_data;
    sprom_legacy #(.aw(8), .dw(32), .MEM_INIT_FILE("rom-fixture.hex")) old_rom(clk,rst,ce,oe,addr,old_data);
    sprom #(.aw(8), .dw(32), .MEM_INIT_FILE("rom-fixture.hex")) new_rom(clk,rst,ce,oe,addr,new_data);
    integer i;
    reg [31:0] random_state = 32'h17e6da42;
    reg [31:0] held;
    initial begin
        // Exercise every address before mixed enable/reset/oe transitions.
        for (i=0;i<256;i=i+1) begin
            @(negedge clk); ce=1; addr=i;
            @(posedge clk); #1;
            if (old_data !== new_data) $fatal(1,"Read mismatch at address %0d",i);
        end
        for (i=0;i<10000;i=i+1) begin
            @(negedge clk);
            random_state = (random_state << 1) ^ (random_state[31] ? 32'h04c11db7 : 0);
            held=new_data;
            addr=random_state[7:0]; ce=random_state[8]; oe=random_state[9]; rst=random_state[10];
            @(posedge clk); #1;
            if (old_data !== new_data) $fatal(1,"Enabled/held read mismatch at iteration %0d",i);
            if (!ce && new_data !== held) $fatal(1,"Output changed while chip disabled");
        end
        $display("PASS ROM: all 256 addresses and 10000 enable/reset/oe transitions equivalent");
        $finish;
    end
endmodule
