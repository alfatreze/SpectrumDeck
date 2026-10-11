`timescale 1ns/1ps
`include "pause-under-test.svh"
module tb_pause_clock;
    reg clk_sys = 0;
    always #5 clk_sys = ~clk_sys;
    reg [4:0] turbo = 31;
    reg cpu_en = 1;
    wire ce_7mp, ce_7mn, ce_cpu_tp, ce_cpu_tn;
    real_divider divider(clk_sys,turbo,cpu_en,ce_7mp,ce_7mn,ce_cpu_tp,ce_cpu_tn);
    // Normal-mode fixture omits selected positive/negative pulses to represent
    // contention. Turbo modes use the actual source divider above.
    reg normal_phase = 0;
    reg [7:0] normal_count = 0;
    always @(posedge clk_sys) if (ce_7mn) begin
        normal_phase <= ~normal_phase;
        normal_count <= normal_count + 1;
    end
    wire normal_p = ce_7mn && !normal_phase && normal_count[2:1] != 3;
    wire normal_n = ce_7mn && normal_phase && normal_count[2:1] != 3;
    wire ce_p = cpu_en && (turbo == 31 ? normal_p : ce_cpu_tp);
    wire ce_n = cpu_en && (turbo == 31 ? normal_n : ce_cpu_tn);
    reg request = 0;
    wire old_pause, new_pause;
    legacy_pause old_latch(clk_sys,ce_p,request,old_pause);
    candidate_pause new_latch(clk_sys,ce_p,request,new_pause);
    integer cycle, mode, comparisons = 0, requests = 0;
    reg [31:0] random_state = 32'h7ace1234;
    reg previous_pause, expected;
    initial begin
        repeat (100) @(negedge clk_sys);
        for (mode=0;mode<5;mode=mode+1) begin
            // Change mode while stopped, then settle before comparing.
            cpu_en=0;
            case(mode) 0:turbo=31; 1:turbo=15; 2:turbo=7; 3:turbo=3; 4:turbo=1; endcase
            repeat (64) @(negedge clk_sys);
            cpu_en=1;
            repeat (64) @(negedge clk_sys);
            for(cycle=0;cycle<10000;cycle=cycle+1) begin
                @(negedge clk_sys);
                random_state=(random_state<<1) ^ (random_state[31] ? 32'h04c11db7 : 0);
                // Update with no positive enable in flight. This qualifies
                // the stable-request behavior, excluding the old clock race.
                if (!ce_p && !ce_n && random_state[7:0] == 8'h11) begin
                    request=~request; requests=requests+1;
                end
                @(posedge clk_sys);
                if ((ce_p | old_pause) !== (ce_p | new_pause) ||
                    (ce_n & ~old_pause) !== (ce_n & ~new_pause))
                    $fatal(1,"Guest enable mismatch mode=%0d cycle=%0d",mode,cycle);
                comparisons=comparisons+1;
            end
        end
        // A write during an active positive enable has a defined next-parent
        // sampling result, without relying on fabric-clock delta ordering.
        wait (ce_p === 1);
        @(negedge clk_sys); request=~request;
        @(posedge clk_sys); expected=request;
        #1;
        if(new_pause !== expected) $fatal(1,"Same-enable request not sampled");
        cpu_en=0; previous_pause=new_pause; request=~request;
        repeat(100) begin
            @(posedge clk_sys); #1;
            if(new_pause !== previous_pause) $fatal(1,"Pause changed with guest enable stopped");
        end
        if(requests < 10) $fatal(1,"Insufficient pause/release coverage");
        $display("PASS pause handoff: %0d guest-enable comparisons, %0d pause/release requests, 5 turbo/normal modes, same-enable write and stopped-enable hold",comparisons,requests);
        $finish;
    end
    initial begin #2000000; $fatal(1,"Timeout"); end
endmodule
