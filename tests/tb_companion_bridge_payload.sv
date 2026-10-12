`timescale 1ns/1ps
// Datatable memory is not used by these command protocol tests.
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,
    input [31:0] data_a,data_b,input wren_a,wren_b,output [31:0] q_a,q_b);
    assign q_a=0;assign q_b=0;
endmodule
module tb_companion_bridge_payload;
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
    wire raw_done;wire [2:0] raw_error;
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
        .target_dataslot_done(raw_done),.target_dataslot_err(raw_error),.target_dataslot_ack_s(ack),.target_dataslot_done_s(done),.target_dataslot_err_s(error),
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
    wire [15:0] captured_id,captured_hi;wire [31:0] captured_offset,captured_base,captured_length,captured_param,captured_resp;
    wire [5:0] captured_flags;
    assign {captured_id,captured_offset,captured_hi,captured_base,captured_length,captured_flags,captured_param,captured_resp}=dut.bridge_command;
    reg release_payload=0;reg [5:0] word_addr=0;
    wire payload_ready,payload_owned,payload_complete,rejected;
    wire [8:0] payload_bytes;wire [2:0] payload_error;wire [31:0] word_data;
    // Test-only local drain observation: real tstate and queue, completed
    // emulated host. It is not a production host-idle/CDC/arbitration binding.
    wire local_drained=dut.tstate==0 && raw_done && !dut.target_dataslot_read_48_queue && !dut.command_valid;
    companion_payload_buffer #(.BUFFER_BASE(32'h60000000)) payload(
        .clk_74a(clk),.reset_n(raw_reset),.start(dut.command_valid && captured_flags[4]),
        .requested_bytes(captured_length[8:0]),.ready(payload_ready),.owned(payload_owned),.complete(payload_complete),
        .transfer_done(raw_done),.transfer_error(raw_error),.release_request(release_payload),.command_drained(local_drained),
        .bridge_wr(wr),.bridge_addr(address),.bridge_wr_data(data),.cpu_clk(pico),.cpu_word_addr(word_addr),.cpu_word_data(word_data),
        .received_bytes(payload_bytes),.result_error(payload_error),.rejected_start(rejected));
    function automatic [7:0] byte_value(input integer n);byte_value=(n*61+29)&255;endfunction
    integer i,j,k,count;
    initial begin
        repeat(15)@(negedge clk);reset_exit();
        for(i=0;i<12;i=i+1)begin
            case(i%6)0:count=1;1:count=3;2:count=64;3:count=65;4:count=255;default:count=256;endcase
            id=16'h345;high_offset=16'h0001;offset=32'hffffff00;length=count;release_payload=0;
            command_send(0);wait(payload_owned);
            if(dut.target_0[15:0]!==16'h0181 || dut.target_20!=={high_offset,id} ||
               dut.target_24!==offset || dut.target_28!==32'h60000000 || dut.target_2C!==count)$fatal(1,"command params");
            if(payload_complete)$fatal(1,"stale command completion captured");
            // Immediate completion without separately observed busy on alternate commands.
            if(i%2==0)begin host_write(32'hf8001000,32'h62750000);wait(ack);end
            for(j=0;j<count;j=j+4)host_write(32'h60000000+j,{byte_value(j),byte_value(j+1),byte_value(j+2),byte_value(j+3)});
            host_write(32'hf8001000,32'h6f6b0000);wait(done && payload_complete);
            if(payload_bytes!=count || payload_error!=0)$fatal(1,"payload count/error");
            for(j=0;j<count;j=j+4)begin
                @(negedge pico);word_addr=j/4;repeat(2)@(negedge pico);
                for(k=0;k<4 && j+k<count;k=k+1)if(word_data[k*8+:8]!==byte_value(j+k))$fatal(1,"payload read");
            end
            repeat(3)@(negedge pico);if(payload_ready)$fatal(1,"unacknowledged payload released");
            @(negedge clk);release_payload=1;wait(payload_ready);@(negedge clk);release_payload=0;
        end
        $display("PASS actual bridge/mailboxes/payload:12 read48 commands,6 lengths, busy/immediate host completion, stale epochs, parameters, payload bytes and local drain");$finish;
    end
    initial begin #20000000;$fatal(1,"bridge/payload timeout");end
endmodule
