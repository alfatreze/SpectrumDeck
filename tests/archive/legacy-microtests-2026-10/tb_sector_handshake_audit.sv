`timescale 1ns/1ps
module tb_sector_handshake_audit;
    reg clk=0;
    always #5 clk=~clk;
    reg [1:0] rd=0;
    reg download=0,complete=0;
    reg [7:0] index=0;
    reg [15:0] id=0;
    wire [1:0] pending,ack;
    sector_under_test dut(clk,rd,download,complete,index,id,pending,ack);
    task tick; begin @(posedge clk); #1; @(negedge clk); end endtask
    task clean;
        begin
            rd=0;download=0;complete=0;index=0;id=0;
            // The production block has no reset: use explicit fixture state
            // to isolate ownership behavior from the separate reset question.
            dut.sd_sector_request=0;dut.sd_ack=0;
            dut.old_sd_rd=0;dut.old_pico_ioctl_complete_ack=0;
            tick;
        end
    endtask
    initial begin
        @(negedge clk);
        for(integer channel=0;channel<2;channel=channel+1) begin
            clean;rd=1<<channel;tick;
            if(pending!==(1<<channel))$fatal(1,"Normal request was not latched");
            id=channel ? 3 : 1;index=id[7:0];download=1;tick;
            if(ack!==(1<<channel)||pending!==0)$fatal(1,"Normal download did not acknowledge requested channel");
            download=0;rd=0;complete=1;tick;
            if(ack!==0)$fatal(1,"Normal completion did not release acknowledgement");
        end
        $display("PASS baseline single-channel start/completion: 2 cases");
        clean;rd=3;tick;id=1;index=1;download=1;tick;
        if(ack!==3||pending!==0)$fatal(1,"Concurrent-channel diagnostic changed; review expected defect");
        $display("DEFECT concurrent requests: disk-1 download acknowledged both channels and removed both pending requests");
        clean;rd=1;tick;id=16'h200;index=8'h80;download=1;tick;
        if(ack!==1||pending!==0)$fatal(1,"Unrelated-file diagnostic changed; review expected defect");
        $display("DEFECT unrelated ROM download: acknowledged pending disk request");
        clean;id=1;index=1;download=1;tick;rd=2;tick;tick;
        if(ack!==2||pending!==0)$fatal(1,"Held-download diagnostic changed; review expected defect");
        $display("DEFECT held download: later request on other channel acknowledged without a new transfer start");
        $display("AUDIT complete: 2 baseline cases, 3 reproduced ownership defects; not peripheral qualification");
        $finish;
    end
    initial begin #10000;$fatal(1,"Audit timeout");end
endmodule
