`timescale 1ns/1ps
module tb_bridge_mailboxes;
    reg supervisor_clk=0,bridge_clk=0,reset=0;
    always #71 supervisor_clk=~supervisor_clk;
    always #7 bridge_clk=~bridge_clk;
    wire sr,br;
    reset_release rs(supervisor_clk,reset,sr), rb(bridge_clk,reset,br);
    reg write=0;
    reg [197:0] command=0;
    wire delivered,valid,taken,status_valid;
    wire [197:0] captured;
    reg [53:0] status=0;
    wire [53:0] received_status;
    bridge_mailboxes dut(supervisor_clk,bridge_clk,sr,br,write,command,
        delivered,valid,captured,status,taken,status_valid,received_status);
    reg [197:0] expected;
    integer count=0,i,before_count;
    always @(posedge bridge_clk) if(br && valid) begin
        if(captured!==expected) $fatal(1,"Bridge command lost fields including 48-bit offset");
        count=count+1;
    end
    task send;
        begin
            @(negedge supervisor_clk);
            expected={$urandom,$urandom,$urandom,$urandom,$urandom,$urandom,$urandom};
            command=expected;write=1;before_count=count;
            // Previous completion must be invalidated after source submission.
            repeat(2) @(negedge supervisor_clk);
            if(received_status[4:0]!==0) $fatal(1,"Stale completion survived a new command epoch");
            wait(delivered);
            // Hold strobe high beyond delivery: must not duplicate command.
            repeat(12) @(negedge supervisor_clk);
            if(count!=before_count+1) $fatal(1,"Command strobe caused duplicate transfer");
            write=0;repeat(2) @(negedge supervisor_clk);
        end
    endtask
    initial begin
        #11;reset=1;wait(sr&&br);
        // Exercise old completion and an independent update snapshot.
        status={1'b1,16'h7abc,32'hfedcba98,1'b1,1'b1,3'b101};
        wait(received_status===status);
        for(i=0;i<100;i=i+1) begin
            send();
            // Model current APF command status; maintain payload until delivered.
            @(negedge bridge_clk);status[4:0]=0;
            wait(received_status[4:0]===0);
            @(negedge bridge_clk);status[4:0]=5'b11101;
            wait(received_status[4:0]===5'b11101);
            if(received_status[53:5]!==status[53:5]) $fatal(1,"Status payload incoherent");
        end
        @(negedge supervisor_clk);write=1;command=expected;
        #1;reset=0;write=0;
        #300;reset=1;wait(sr&&br);
        repeat(30) @(negedge supervisor_clk);
        if(delivered || valid) $fatal(1,"Ghost command after reset");
        $display("PASS bridge adapter: 100 commands, 48-bit payload, held strobes, epoch rejection, coherent status and reset");
        $finish;
    end
    initial begin #5000000;$fatal(1,"Bridge adapter timeout");end
endmodule
