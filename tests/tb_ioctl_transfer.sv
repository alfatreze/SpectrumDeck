`timescale 1ns/1ps
`include "ioctl-under-test.svh"
module tb_ioctl_transfer;
    reg clk=0,reset_n=0;
    always #5 clk=~clk;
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
    ioctl_under_test dut(clk,reset_n,request,size,offset,wait_core,complete_ack,
        capture_ack,apf_ack,apf_done,apf_error,strobe,wr,complete,download,
        address,block_length,block_offset,block_high,error,state,byte_value);
    integer commands=0,bytes=0,delay_count=0;
    reg outstanding=0,old_wr=0,immediate=0;
    reg [47:0] next_offset;
    always @(posedge clk) if(!reset_n) begin
        capture_ack<=0;apf_ack<=0;apf_done<=0;apf_error<=0;
        outstanding<=0;old_wr<=0;delay_count<=0;
    end else begin
        old_wr<=wr;
        if(wr && !old_wr) begin
            if(address!==bytes || byte_value!==(bytes%4)) $fatal(1,"Byte order or address mismatch");
            bytes=bytes+1;
        end
        if(strobe && !outstanding) begin
            if({block_high,block_offset}!==next_offset) $fatal(1,"48-bit block offset/carry mismatch");
            if(block_length==0 || block_length>1024) $fatal(1,"Invalid block length");
            next_offset=next_offset+block_length;
            commands=commands+1;
            outstanding<=1;delay_count<=0;capture_ack<=0;apf_ack<=0;apf_done<=0;apf_error<=0;
        end
        if(outstanding) begin
            delay_count<=delay_count+1;
            if(delay_count==12) capture_ack<=1;
            if(delay_count==22 && !immediate) apf_ack<=1;
            if(delay_count==25) begin apf_done<=1;apf_error<=requested_error;end
            if(!strobe && delay_count>25) begin outstanding<=0;capture_ack<=0;end
        end
    end
    task run(input integer length,input bit instant,input [2:0] failure);
        integer expected_blocks;
        begin
            @(negedge clk);reset_n=0;request=0;complete_ack=0;
            repeat(4) @(negedge clk);commands=0;bytes=0;
            size=length;offset=48'h1234fffffffa;next_offset=offset;
            immediate=instant;requested_error=failure;
            reset_n=1;repeat(3) @(negedge clk);request=1;
            @(negedge clk);request=0;
            // Stall the client while command delivery is outstanding.
            repeat(5) @(negedge clk);wait_core=1;
            repeat(20) @(negedge clk);wait_core=0;
            wait(complete);@(negedge clk);
            expected_blocks=failure!=0?1:(length+1023)/1024;
            if(commands!=expected_blocks || bytes!=(failure!=0?0:length) || error!==failure || download)
                $fatal(1,"Transfer result mismatch length=%0d commands=%0d bytes=%0d error=%0d",length,commands,bytes,error);
            complete_ack=1;repeat(2) @(negedge clk);complete_ack=0;
            if(state!=0) $fatal(1,"Transfer did not return to idle");
        end
    endtask
    initial begin
        run(0,0,0);run(1,0,0);run(1023,0,0);run(1024,1,0);run(1025,1,0);run(1024,1,3);
        $display("PASS actual IOCTL state machine: 0/1/1023/1024/1025 bytes, 48-bit carry, held capture ack, stalls, immediate completion, error stops data");$finish;
    end
    initial begin #1000000;$fatal(1,"IOCTL regression timeout state=%0d",state);end
endmodule
