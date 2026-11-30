`timescale 1ns/1ps
// Datatable memory is not used by these command protocol tests.
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,
    input [31:0] data_a,data_b,input wren_a,wren_b,output [31:0] q_a,q_b);
    assign q_a=0;assign q_b=0;
endmodule
module tb_core_bridge_cmd;
    reg clk=0,pico=0;
    always #7 clk=~clk;
    always #71 pico=~pico;
    wire raw_reset,sr;
    reset_release release_cpu(pico,raw_reset,sr);
    reg wr=0;
    reg [31:0] address=0,data=0;
    reg strobe=0,read48=0,getfile=0;
    reg [15:0] id=0,high_offset=0;
    reg [31:0] offset=0,length=0,response_pointer=0;
    wire received,ack,done;
    wire [2:0] error;
    wire update;
    wire [15:0] update_id;
    wire [31:0] update_size;
    core_bridge_cmd dut(.clk(clk),.reset_n(raw_reset),.bridge_endian_little(1'b0),
        .bridge_addr(address),.bridge_rd(1'b0),.bridge_wr(wr),.bridge_wr_data(data),
        .status_boot_done(1'b1),.status_setup_done(1'b0),.status_running(raw_reset),
        .dataslot_requestread_ack(1'b0),.dataslot_requestread_ok(1'b1),
        .dataslot_requestwrite_ack(1'b0),.dataslot_requestwrite_ok(1'b1),
        .savestate_supported(1'b0),.savestate_start_ack(1'b0),.savestate_load_ack(1'b0),
        .target_dataslot_read_s(1'b0),.target_dataslot_read_48_s(read48),
        .target_dataslot_write_s(1'b0),.target_dataslot_write_48_s(1'b0),
        .target_dataslot_getfile_s(getfile),.target_dataslot_openfile_s(1'b0),
        .target_dataslot_id_s(id),.target_dataslot_slotoffset_s(offset),
        .target_dataslot_slotoffset_48_s(high_offset),.target_dataslot_bridgeaddr_s(32'h60000000),
        .target_dataslot_length_s(length),.target_buffer_param_struct(32'h70000000),
        .target_buffer_resp_struct(response_pointer),.i_clk_sync(pico),
        .supervisor_reset_n(sr),.i_write_strobe(strobe),.i_request_flag(1'b0),.o_ack_flag(received),
        .target_dataslot_ack_s(ack),.target_dataslot_done_s(done),.target_dataslot_err_s(error),
        .dataslot_update_s(update),.dataslot_update_id_s(update_id),.dataslot_update_size_s(update_size),
        .datatable_addr(10'b0),.datatable_wren(1'b0),.datatable_data(32'b0));
    task host_write(input [31:0] a,input [31:0] d);
        begin @(negedge clk);address=a;data=d;wr=1;
            @(negedge clk);wr=0;repeat(2) @(negedge clk);end
    endtask
    task reset_exit;
        begin host_write(32'hf8000000,32'h434d0011);wait(sr);end
    endtask
    task command_send(input filename);
        begin
            @(negedge pico);read48=!filename;getfile=filename;strobe=1;
            repeat(2) @(negedge pico);
            if(ack || done) $fatal(1,"Previous APF flags leaked into new command");
            wait(received);@(negedge pico);strobe=0;read48=0;getfile=0;
            wait(dut.target_0[31:16]===16'h636d);
        end
    endtask
    integer i;
    initial begin
        repeat(15) @(negedge clk);reset_exit();
        for(i=0;i<20;i=i+1) begin
            id=i;high_offset=16'hbeef;offset=32'hfedcba98;length=i==0?1:i==1?1023:1024;
            command_send(0);
            if(dut.target_0[15:0]!==16'h0181 || dut.target_20!=={high_offset,id} ||
                dut.target_24!==offset || dut.target_28!==32'h60000000 || dut.target_2C!==length)
                $fatal(1,"48-bit read command APF parameters mismatch");
            host_write(32'hf8001000,32'h62750000);wait(ack);
            host_write(32'hf8001000,32'h6f6b0003);wait(done);
            if(error!==3) $fatal(1,"APF error not propagated coherently");
        end
        id=16'h4321;response_pointer=32'h70000000;
        command_send(1);
        if(dut.target_0[15:0]!==16'h0190 || dut.target_20!==32'h4321 || dut.target_24!==response_pointer)
            $fatal(1,"Filename pointer was not captured with command");
        // APF may finish immediately without a separately observed busy state.
        host_write(32'hf8001000,32'h6f6b0000);wait(done);
        // Host update has priority over clearing a previously exported update.
        host_write(32'hf8000020,32'h00005678);host_write(32'hf8000024,32'h89abcdef);
        host_write(32'hf8000000,32'h434d008a);
        wait(update);if(update_id!==16'h5678 || update_size!==32'h89abcdef)
            $fatal(1,"Host update incoherent");
        // Assert APF reset during a pending command, then reboot.
        @(negedge pico);strobe=1;getfile=1;
        host_write(32'hf8000000,32'h434d0010);wait(!sr);
        strobe=0;getfile=0;reset_exit();repeat(40) @(negedge pico);
        if(received || ack || done || dut.tstate!==0) $fatal(1,"Ghost completion/target command after reset");
        $display("PASS actual APF bridge: 20 read48 commands, short/final blocks, filename pointer, error/status/update, immediate completion and reset");
        $finish;
    end
    initial begin #1000000;$display("debug raw=%b sr=%b hstate=%d tstate=%d host=%h target=%h i=%d ack=%b done=%b",raw_reset,sr,dut.hstate,dut.tstate,dut.host_0,dut.target_0,i,ack,done);$fatal(1,"Actual APF bridge timeout");end
endmodule
