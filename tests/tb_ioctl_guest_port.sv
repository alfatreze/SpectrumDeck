`timescale 1ns/1ps
`include "ioctl-under-test.svh"
`include "guest-memory-under-test.svh"
// Only the vendor clock-output primitive is stubbed; memory FSM is real RTL.
module altddio_out #(parameter extend_oe_disable="OFF", intended_device_family="Cyclone V",
    invert_output="OFF", lpm_hint="UNUSED", lpm_type="altddio_out",
    oe_reg="UNREGISTERED", power_up_high="OFF", width=1)(
    input datain_h,datain_l,outclock,aclr,aset,oe,outclocken,sclr,sset,output dataout);
    assign dataout=outclock;
endmodule
// Real source FSM driving the fast-domain port at the actual 16:1 relationship.
module tb_ioctl_guest_port;
    reg fast_clk=0, reset_n=0;
    always #5 fast_clk=~fast_clk;
    reg [3:0] divider=0;
    always @(posedge fast_clk) divider<=divider+1'b1;
    wire clk=(divider==0);
    reg request=0,complete_ack=0,wait_core=0;
    reg [31:0] size=0;
    reg [47:0] offset=0;
    reg capture_ack=0,apf_ack=0,apf_done=0;
    reg [2:0] apf_error=0,requested_error=0;
    wire strobe,wr,complete,download;
    wire [31:0] address,block_length,block_offset;
    wire [15:0] block_high;
    wire [2:0] error;
    wire [4:0] state;
    wire [7:0] byte_value;
    wire old_snap_wait,new_snap_wait;
    ioctl_under_test dut(clk,reset_n,request,size,offset,(wait_core || old_snap_wait || new_snap_wait),complete_ack,
        capture_ack,apf_ack,apf_done,apf_error,strobe,wr,complete,download,
        address,block_length,block_offset,block_high,error,state,byte_value);
    reg [15:0] route_id=0;
    reg [7:0] route_index=0;
    wire gd,gw,gp,gr;
    wire [31:0] ga;
    wire [7:0] gb,gi;
    wire [15:0] gid;
    ioctl_guest_port port(fast_clk,reset_n,download,wr,address,byte_value,
        route_index,route_id,gd,gw,gp,ga,gb,gi,gid,gr);
    integer commands=0,source_bytes=0,guest_bytes=0,delay_count=0;
    reg outstanding=0,old_wr=0,immediate=0,previous_guest_wr=0;
    reg [47:0] next_offset;
    integer wait_edges=0;
    reg old_source_wr=0, old_pulse=0;
    always @(posedge fast_clk) if(!reset_n) begin old_source_wr<=0;old_pulse<=0;end
    else begin old_source_wr<=wr;old_pulse<=wr && !old_source_wr;end
    wire old_snap_wr,new_snap_wr;
    wire [24:0] old_snap_addr,new_snap_addr;
    wire [7:0] old_snap_data,new_snap_data;
    wire [211:0] old_regs,new_regs;
    wire [4:0] old_hw,new_hw;
    reg snapshot_ram_ready=1;
    integer snapshot_busy=0,old_snapshot_writes=0,new_snapshot_writes=0;
    reg [32:0] expected_snapshot[0:2047];
    snap_loader #(1,2,3,4) old_snapshot(.clk_sys(fast_clk),.cpu_reset_ready(1'b1),
        .ioctl_download(download && route_index[4:0]==4),.ioctl_addr(address[24:0]),
        .ioctl_data(byte_value),.ioctl_wr(old_pulse),.ioctl_wait(old_snap_wait),
        .snap_sna(route_index[6]),.ram_ready(snapshot_ram_ready),.REG(old_regs),
        .addr(old_snap_addr),.dout(old_snap_data),.wr(old_snap_wr),.hw(old_hw),.hw_ack(old_hw));
    snap_loader #(1,2,3,4) new_snapshot(.clk_sys(fast_clk),.cpu_reset_ready(1'b1),
        .ioctl_download(gd && gi[4:0]==4),.ioctl_addr(ga[24:0]),
        .ioctl_data(gb),.ioctl_wr(gp),.ioctl_wait(new_snap_wait),
        .snap_sna(gi[6]),.ram_ready(snapshot_ram_ready),.REG(new_regs),
        .addr(new_snap_addr),.dout(new_snap_data),.wr(new_snap_wr),.hw(new_hw),.hw_ack(new_hw));
    always @(posedge fast_clk) begin
        if(!reset_n) begin snapshot_busy=0;snapshot_ram_ready=1;end
        else begin
            if(old_snap_wr || new_snap_wr) snapshot_busy=24;
            else if(snapshot_busy!=0) snapshot_busy=snapshot_busy-1;
            snapshot_ram_ready=snapshot_busy==0;
            if(old_snap_wr) begin
                expected_snapshot[old_snapshot_writes]={old_snap_addr,old_snap_data};
                old_snapshot_writes=old_snapshot_writes+1;
            end
            if(new_snap_wr) begin
                if(new_snapshot_writes>=old_snapshot_writes ||
                    {new_snap_addr,new_snap_data}!==expected_snapshot[new_snapshot_writes])
                    $fatal(1,"Snapshot decoder write trace changed");
                new_snapshot_writes=new_snapshot_writes+1;
            end
        end
    end
    wire [24:0] old_mem_addr,new_mem_addr;
    wire [7:0] old_mem_data,new_mem_data;
    wire old_mem_wr,new_mem_wr,old_mem_rd,new_mem_rd;
    ioctl_memory_mux old_mux(fast_clk,download,wr,address,byte_value,route_id,route_index,
        old_mem_addr,old_mem_data,old_mem_wr,old_mem_rd,download && route_id==16'h200);
    ioctl_memory_mux new_mux(fast_clk,gd,gw,ga,gb,gid,gi,
        new_mem_addr,new_mem_data,new_mem_wr,new_mem_rd,gr);
    wire [15:0] old_dq,new_dq;
    wire old_we_n,old_ras_n,old_cas_n,new_we_n,new_ras_n,new_cas_n;
    wire old_memory_ready,new_memory_ready;
    sdram old_memory(.clk(fast_clk),.init(1'b0),.addr(old_mem_addr),.din(old_mem_data),
        .we(old_mem_wr),.rd(old_mem_rd),.SDRAM_DQ(old_dq),
        .ready(old_memory_ready),.SDRAM_nWE(old_we_n),.SDRAM_nRAS(old_ras_n),.SDRAM_nCAS(old_cas_n));
    sdram new_memory(.clk(fast_clk),.init(1'b0),.addr(new_mem_addr),.din(new_mem_data),
        .we(new_mem_wr),.rd(new_mem_rd),.SDRAM_DQ(new_dq),
        .ready(new_memory_ready),.SDRAM_nWE(new_we_n),.SDRAM_nRAS(new_ras_n),.SDRAM_nCAS(new_cas_n));
    integer old_writes=0,new_writes=0;
    reg check_memory=1;
    always @(posedge fast_clk) begin
        #1;
        if(check_memory && reset_n && {old_ras_n,old_cas_n,old_we_n}==3'b100) begin
            if(old_memory.save_addr!==(route_id==16'h200 ? 25'h14c000 : 25'h400000)+old_writes
                || old_dq!==(16'h0101*(old_writes%4))) $fatal(1,"Original SDRAM write mismatch");
            old_writes=old_writes+1;
        end
        if(check_memory && reset_n && {new_ras_n,new_cas_n,new_we_n}==3'b100) begin
            if(new_memory.save_addr!==(route_id==16'h200 ? 25'h14c000 : 25'h400000)+new_writes
                || new_dq!==(16'h0101*(new_writes%4))) $fatal(1,"Pipelined SDRAM write mismatch");
            new_writes=new_writes+1;
        end
    end
    always @(posedge fast_clk) if(!reset_n) begin
        guest_bytes=0; previous_guest_wr=0;
    end else begin
        if(gr !== (gd && gid==16'h200)) $fatal(1,"ROM route not matched to captured tuple");
        if(gp !== (gw && !previous_guest_wr)) $fatal(1,"Pulse/level mismatch");
        previous_guest_wr=gw;
        if(gp) begin
            if(!gd || ga!==guest_bytes || gb!==(guest_bytes%4) || gi!==route_index || gid!==route_id)
                $fatal(1,"Guest payload/strobe/routing mismatch at %0d",guest_bytes);
            guest_bytes=guest_bytes+1;
        end
    end
    always @(posedge clk) if(!reset_n) begin
        capture_ack<=0;apf_ack<=0;apf_done<=0;apf_error<=0;
        outstanding<=0;old_wr<=0;delay_count<=0;
    end else begin
        old_wr<=wr;
        if(wr && !old_wr) source_bytes=source_bytes+1;
        if(strobe && !outstanding) begin
            if({block_high,block_offset}!==next_offset) $fatal(1,"Block offset mismatch");
            next_offset=next_offset+block_length;
            commands=commands+1;
            outstanding<=1;delay_count<=0;capture_ack<=0;apf_ack<=0;apf_done<=0;
        end
        if(outstanding) begin
            delay_count<=delay_count+1;
            if(delay_count==12) capture_ack<=1;
            if(delay_count==22 && !immediate) apf_ack<=1;
            if(delay_count==25) begin apf_done<=1;apf_error<=requested_error;end
            if(!strobe && delay_count>25) begin outstanding<=0;capture_ack<=0;end
        end
    end
    // Exercise waits while wr is high, not only while APF delivery is pending.
    // This is a guest backpressure fixture, not a complete snapshot decoder.
    always @(negedge clk) if(!reset_n) begin wait_core=0;wait_edges=0;end
    else if(wait_edges!=0) begin
        wait_edges=wait_edges-1;
        if(wait_edges==0) wait_core=0;
    end else if(state==8 && (address[3:0]==3)) begin
        wait_core=1;wait_edges=3;
    end
    task run(input integer length,input [15:0] id,input [7:0] index,input [2:0] failure);
        begin
            @(negedge clk);reset_n=0;request=0;complete_ack=0;
            repeat(4) @(negedge clk);commands=0;source_bytes=0;old_writes=0;new_writes=0;
            old_snapshot_writes=0;new_snapshot_writes=0;
            route_id=id;route_index=index;size=length;offset=48'h1234fffffffa;next_offset=offset;
            requested_error=failure;immediate=length==1024;
            reset_n=1;repeat(3) @(negedge clk);request=1;
            @(negedge clk);request=0;
            wait(complete);repeat(4) @(posedge fast_clk);#1;
            if(gd || gw || gp || ga!==length && failure==0)
                $fatal(1,"Guest final download/size not delivered");
            if(source_bytes!=(failure?0:length) || guest_bytes!=source_bytes || error!==failure)
                $fatal(1,"Lost/duplicated bytes length=%0d source=%0d guest=%0d",length,source_bytes,guest_bytes);
            repeat(32) @(posedge fast_clk);
            if(old_writes!=source_bytes || new_writes!=source_bytes)
                $fatal(1,"SDRAM writes missing old=%0d new=%0d source=%0d",old_writes,new_writes,source_bytes);
            if(index[4:0]==4 && (old_snapshot_writes!=new_snapshot_writes ||
                old_snapshot_writes!=length-(index[6]?27:30) || old_regs!==new_regs))
                $fatal(1,"Snapshot final registers/write count changed");
            complete_ack=1;repeat(2) @(negedge clk);complete_ack=0;
            if(state!=0) $fatal(1,"Did not return to idle");
        end
    endtask
    initial begin
        wait(old_memory_ready && new_memory_ready); // actual startup completion
        @(negedge fast_clk);
        run(0,16'h200,0,0);run(1,16'h200,0,0);
        run(1023,16'h200,0,0);run(1024,16'h100,2,0);
        run(1025,16'h100,4,0);run(1025,16'h100,8'h44,0);run(1025,16'h100,8'h81,0);
        run(1024,16'h100,3,3);
        // Cancel during an active write; no stale pulse may survive joint reset.
        check_memory=0;
        @(negedge clk);reset_n=0;request=0;
        repeat(4) @(negedge clk);next_offset=offset;requested_error=0;reset_n=1;
        repeat(3) @(negedge clk);size=1024;request=1;
        @(negedge clk);request=0;
        wait(gp);#2;reset_n=0;#1;
        if(gd || gw || gp) $fatal(1,"Reset left an active guest write");
        repeat(4) @(negedge clk);reset_n=1;
        repeat(4) @(negedge clk);
        if(gp || gd || gw) $fatal(1,"Stale transfer after reset");
        $display("PASS actual IOCTL + guest port + SDRAM + Z80/SNA decoders: 16:1 clocks, byte/block boundaries, coherent routing, old/new memory writes, held-write waits, final size/error/reset");
        $finish;
    end
    initial begin #20000000; $fatal(1,"Timeout state=%0d",state);end
endmodule
