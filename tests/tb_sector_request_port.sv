`timescale 1ns/1ps
module tb_sector_request_port;
    reg clk=0,reset_n=0,download=0,complete=0;
    reg [1:0] rd=0;
    reg [15:0] slot=0;
    reg [7:0] index=0;
    wire [1:0] pending,ack;
    sector_request_port dut(clk,reset_n,rd,download,slot,complete,index,pending,ack);
    always #5 clk=~clk;
    task tick; begin @(posedge clk);#1;@(negedge clk);end endtask
    task clean;
        begin reset_n=0;download=0;complete=0;rd=0;slot=0;index=0;tick;reset_n=1;tick;end
    endtask
    task check(input [1:0] expected_pending,expected_ack);
        begin if(pending!==expected_pending||ack!==expected_ack)
            $fatal(1,"slot=%h index=%h pending=%b expected=%b ack=%b expected=%b",slot,index,pending,expected_pending,ack,expected_ack);end
    endtask
    initial begin
        @(negedge clk);
        for(integer channel=0;channel<2;channel=channel+1)begin
            clean;rd=1<<channel;tick;check(1<<channel,0);
            repeat(10)tick;check(1<<channel,0); // delayed service
            slot=channel?3:1;index=slot[7:0];download=1;tick;check(0,1<<channel);
            rd=0;download=0;tick;complete=1;tick;check(0,0);
        end
        clean;rd=3;tick;slot=1;index=1;download=1;tick;check(2,1);
        download=0;rd=0;complete=1;tick;check(2,0);
        complete=0;tick;slot=3;index=3;download=1;tick;check(0,2);
        clean;rd=1;tick;slot=16'h200;download=1;tick;check(1,0);
        clean;slot=1;index=1;download=1;tick;rd=2;tick;repeat(4)tick;check(2,0);
        download=0;tick;slot=3;index=3;download=1;tick;check(0,2);
        // Completion for the other channel must not clear current ownership.
        index=1;complete=1;tick;check(0,2);complete=0;tick;
        index=3;complete=1;tick;check(0,0);
        // Repeated requests on the same channel require a new read edge.
        clean;
        for(integer n=0;n<20;n=n+1)begin
            rd=1;tick;slot=1;index=1;download=1;tick;check(0,1);
            rd=0;download=0;tick;complete=1;tick;check(0,0);
            complete=0;tick;
        end
        rd=3;tick;slot=3;index=3;download=1;tick;check(1,2);
        reset_n=0;tick;check(0,0);
        rd=0;download=0;complete=0;reset_n=1;tick;check(0,0);
        $display("PASS sector ownership: delayed service, simultaneous channels, unrelated slot, held request, indexed completion, 20 repeated sectors, reset");
        $finish;
    end
    initial begin #20000;$fatal(1,"Sector port timeout");end
endmodule
