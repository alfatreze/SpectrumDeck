`timescale 1ns/1ps
module tb_cdc_mailbox;
    reg src_clk=0, dst_clk=0, reset=0;
    integer src_half=5, dst_half=7;
    reg src_run=1, dst_run=1;
    always begin #(src_half); if(src_run) src_clk=~src_clk; end
    always begin #(dst_half); if(dst_run) dst_clk=~dst_clk; end
    wire sr, dr;
    reset_release rs(src_clk,reset,sr), rd(dst_clk,reset,dr);
    reg valid=0, ready=0;
    wire source_ready, destination_valid;
    reg [198:0] data;
    wire [198:0] received;
    cdc_mailbox #(.WIDTH(199)) dut(src_clk,sr,valid,source_ready,data,
        dst_clk,dr,destination_valid,ready,received);
    reg [198:0] expected[0:1023];
    integer sent=0, consumed=0, checked=0, epoch=0, i, j;
    reg [198:0] stalled;
    reg was_stalled=0;
    always @(posedge src_clk) if(sr && valid && source_ready) begin
        expected[sent]=data;
        sent=sent+1;
    end
    always @(posedge dst_clk) begin
        if(!dr) was_stalled=0;
        else begin
            if(was_stalled && (!destination_valid || received!==stalled))
                $fatal(1,"Payload/valid changed under backpressure");
            was_stalled=destination_valid && !ready;
            stalled=received;
            if(destination_valid && ready) begin
                if(consumed>=sent || received!==expected[consumed])
                    $fatal(1,"Lost, duplicate or incoherent transfer epoch=%0d item=%0d",epoch,consumed);
                consumed=consumed+1; checked=checked+1;
            end
        end
    end
    task reset_both;
        begin
            reset=0; valid=0; ready=0;
            #1;
            if(sr!==0 || dr!==0) $fatal(1,"Reset assertion was not asynchronous");
            #(src_half*9+dst_half*9);
            sent=0; consumed=0; was_stalled=0; epoch=epoch+1;
            reset=1; wait(sr && dr);
        end
    endtask
    initial begin
        reset_both();
        for(j=0;j<3;j=j+1) begin
            case(j) 0:begin src_half=5;dst_half=7;end
                1:begin src_half=71;dst_half=7;end
                2:begin src_half=7;dst_half=71;end endcase
            fork
                begin
                    for(i=0;i<100;i=i+1) begin
                        @(negedge src_clk);
                        data={$urandom,$urandom,$urandom,$urandom,$urandom,$urandom,$urandom};valid=1;
                        do @(posedge src_clk); while(!source_ready);
                        @(negedge src_clk);valid=0;
                        repeat($urandom_range(0,3)) @(negedge src_clk);
                    end
                end
                begin
                    while(consumed<100) begin
                        @(negedge dst_clk);ready=$urandom_range(0,3)!=0;
                    end
                end
            join
            wait(source_ready);reset_both();
        end
        // Reset cancels a transfer at different points of synchronization/capture.
        src_half=5;dst_half=7;
        for(j=0;j<16;j=j+1) begin
            @(negedge src_clk);valid=1;data=j;
            do @(posedge src_clk);while(!source_ready);
            @(negedge src_clk);valid=0;
            #(j*5+1);reset_both();
            ready=1;repeat(20) @(negedge dst_clk);
            if(destination_valid || consumed!=0) $fatal(1,"Ghost transfer after reset");
        end
        // Destination clock may stop with one command pending.
        @(negedge dst_clk);dst_run=0;ready=1;
        @(negedge src_clk);valid=1;data=199'h1234;
        do @(posedge src_clk);while(!source_ready);
        @(negedge src_clk);valid=0;
        repeat(30) @(negedge src_clk);
        if(source_ready || dut.held_data!==199'h1234) $fatal(1,"Stopped-clock transfer was released early");
        dst_run=1;wait(consumed==1);wait(source_ready);
        $display("PASS mailbox: %0d coherent transfers, 16 reset cancellation points, stalled receiver and stopped destination clock",checked);
        $finish;
    end
    initial begin #10000000;$fatal(1,"Mailbox test timeout");end
endmodule
