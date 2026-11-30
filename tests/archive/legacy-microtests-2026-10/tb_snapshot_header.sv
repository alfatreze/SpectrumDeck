`timescale 1ns/1ps
module tb_snapshot_header;
    reg clk=0,download=0,wr=0,sna=0,ready=1;
    always #5 clk=~clk;
    reg [24:0] addr=0;
    reg [7:0] data=0;
    snap_loader_original #(1,2,3,4) original(.clk_sys(clk),.ioctl_download(download),
        .ioctl_addr(addr),.ioctl_data(data),.ioctl_wr(wr),.snap_sna(sna),
        .ram_ready(ready),.hw_ack(original.hw));
    snap_loader #(1,2,3,4) revised(.clk_sys(clk),.cpu_reset_ready(1'b1),.ioctl_download(download),
        .ioctl_addr(addr),.ioctl_data(data),.ioctl_wr(wr),.snap_sna(sna),
        .ram_ready(ready),.hw_ack(revised.hw));
    integer edges=0,bytes=0,alias12=0,alias30=0,memory_writes=0;
    reg [31:0] noise=32'h184723ab;
    always @(negedge clk) begin
        noise={noise[30:0],noise[31]^noise[21]^noise[1]^noise[0]};
        ready=noise[0] || noise[3];
    end
    always @(posedge clk) begin
        if(download && wr && !sna && addr==140 && original.snap_hdrlen>140 && !original.snap_REG[79:64]) alias12=alias12+1;
        if(download && wr && !sna && addr==158 && original.snap_hdrlen>158) alias30=alias30+1;
        #1;
        if({original.REG,original.addr,original.dout,original.wr,
            original.reset,original.hwset,original.hw,original.border,original.reg_1ffd,
            original.reg_7ffd,original.ioctl_wait,original.snap_hdrlen,original.hdrv1} !==
           {revised.REG,revised.addr,revised.dout,revised.wr,
            revised.reset,revised.hwset,revised.hw,revised.border,revised.reg_1ffd,
            revised.reg_7ffd,revised.ioctl_wait,revised.snap_hdrlen,revised.hdrv1})
            $fatal(1,"Snapshot mismatch at edge %0d address %h header %d/%d",edges,addr,original.snap_hdrlen,revised.snap_hdrlen);
        // New-file cancellation intentionally clears stale/unknown REGSet.
        // The ready CPU retains the predecessor's completed-file window.
        if(!download && original.REGSet!==1'bx && original.REGSet!==revised.REGSet)
            $fatal(1,"Ready-CPU snapshot restore window changed");
        if(revised.wr===1'b1) memory_writes=memory_writes+1;
        edges=edges+1;
    end
    task put(input [24:0] position,input [7:0] value);
        integer timeout;
        begin
            timeout=0;
            while(original.ioctl_wait===1'b1) begin
                @(negedge clk); timeout=timeout+1;
                if(timeout>2048) $fatal(1,"Snapshot wait timeout");
            end
            @(negedge clk);addr=position;data=value;wr=1;
            @(negedge clk);wr=0;bytes=bytes+1;
            repeat(2) @(negedge clk);
        end
    endtask
    task begin_file(input bit is_sna);
        begin
            @(negedge clk);wr=0;download=0;
            repeat(8) @(negedge clk);
            memory_writes=0;sna=is_sna;download=1;
            repeat(4) @(negedge clk);
        end
    endtask
    task end_file;
        begin
            while(original.ioctl_wait===1'b1) @(negedge clk);
            repeat(8) @(negedge clk);download=0;
            repeat(12) @(negedge clk);
        end
    endtask
    integer i,j;
    initial begin
        repeat(8) @(negedge clk);
        // Every extended-header length byte, including 8-bit overflow.
        for(j=0;j<256;j=j+1) begin
            begin_file(0);
            for(i=0;i<30;i=i+1) put(i,(i==6 || i==7)?0:i);
            put(30,j);put(31,0);
            for(i=32;i<90;i=i+1) put(i,(i==34)?4:i);
            // Addresses sharing low decode bits must still respect full bounds.
            put(25'h100000c,8'hff);put(25'h100001e,8'hff);
            put(32,0);put(33,0);put(158,j);put(140,8'h21);put(12,8'h21);put(30,j);put(12,0);
            end_file;
        end
        // Complete uncompressed 48K snapshots, with memory-ready stalls.
        for(j=0;j<2;j=j+1) begin
            begin_file(j!=0);
            for(i=0;i<(j?27:30);i=i+1) put(i,(i==6)?8'h34:(i==7)?8'h12:0);
            for(i=0;i<49152;i=i+1) put(i+(j?27:30),i);
            end_file;
            if(memory_writes!=49152 || (^revised.REG===1'bx))
                $fatal(1,"Incomplete 48K snapshot: writes=%0d",memory_writes);
        end
        // v1 RLE: literal ED, repeated runs and zero-count terminator.
        begin_file(0);
        for(i=0;i<30;i=i+1) put(i,(i==6)?1:(i==12)?8'h20:0);
        put(30,8'hed);put(31,8'h12);
        put(32,8'hed);put(33,8'hed);put(34,255);put(35,8'h77);
        put(36,8'hed);put(37,8'hed);put(38,0);put(39,0);
        end_file;
        if(alias12==0 || alias30==0) $fatal(1,"Header alias coverage absent");
        $display("PASS snapshot header: %0d cycle comparisons / %0d bytes, 256 lengths, overflow/aliases, full Z80/SNA 48K, RLE and ready stalls",edges,bytes);
        $finish;
    end
    initial begin #10000000; $fatal(1,"Timeout");end
endmodule
