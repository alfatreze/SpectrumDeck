`timescale 1ns/1ps
module tb_controller_snapshot;
    reg src_clk=0, dst_clk=0, reset_n=0, dst_run=1;
    always #7 src_clk=~src_clk;
    always begin #74; if(dst_run) dst_clk=~dst_clk; end
    wire sr, dr;
    reset_release rs(src_clk,reset_n,sr), rd(dst_clk,reset_n,dr);
    reg [15:0] buttons=0;
    wire [15:0] sampled;
    controller_snapshot dut(src_clk,sr,buttons,dst_clk,dr,sampled);
    integer i, cycles;
    reg [15:0] old_buttons;
    task update_buttons(input [15:0] next_buttons);
        begin
            @(negedge src_clk); old_buttons=sampled; buttons=next_buttons;
            cycles=0;
            while(sampled!==next_buttons && cycles<120) begin
                @(posedge src_clk); #1; cycles=cycles+1;
                if(sampled!==old_buttons && sampled!==next_buttons)
                    $fatal(1,"Incoherent chord");
            end
            if(sampled!==next_buttons) $fatal(1,"Handoff exceeds 120 source edges");
            repeat(120-cycles) @(posedge src_clk);
            #1;
            if(!dut.ready) $fatal(1,"Returned acknowledgement exceeds 120 source edges");
            // Conservative minimum complete received-word interval from APF RTL.
            repeat(1632-120) @(posedge src_clk);
        end
    endtask
    initial begin
        #1; reset_n=1; wait(sr && dr);
        for(i=0;i<100;i=i+1) begin
            update_buttons(16'h4010); // Select+A together
            update_buttons(0);       // one-word tap release
            update_buttons($urandom);
        end
        @(negedge dst_clk); dst_run=0;
        @(negedge src_clk); buttons=16'h0001;
        repeat(200) @(posedge src_clk);
        buttons=16'h4001;
        repeat(200) @(posedge src_clk);
        buttons=16'h8001;
        repeat(200) @(posedge src_clk);
        dst_run=1;
        repeat(250) @(posedge src_clk);
        if(sampled!==16'h8001) $fatal(1,"Latest stopped-clock level not delivered");
        reset_n=0; #1;
        if(sampled!==0) $fatal(1,"Reset did not neutralize controller");
        reset_n=1; wait(sr && dr);
        repeat(120) @(posedge src_clk);
        if(sampled!==buttons) $fatal(1,"Held buttons not restored after reset");
        $display("PASS controller snapshots: 300 words/chords/tap releases, <120-edge delivery, stopped-clock convergence and reset");
        $finish;
    end
    initial begin #10000000; $fatal(1,"Timeout"); end
endmodule
