`timescale 1ns/1ps
// Datatable memory is not used by these command protocol tests.
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,
    input [31:0] data_a,data_b,input wren_a,wren_b,output [31:0] q_a,q_b);
    assign q_a=0;assign q_b=0;
endmodule
module tb_companion_transport_chain;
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
    wire lg,cg,reject,cstrobe,busy,owner,accepted,exhausted,creceived,cidle,bvalid,bowner,accept_ready;
    wire [197:0] packet,bpacket;wire [31:0] accepted_ticket,reserved,bticket;
    wire [15:0] bid,bhi;wire [31:0] boffset,bbase,blength,bparam,bresp;wire [5:0] bflags;
    core_bridge_cmd dut(.clk(clk),.reset_n(raw_reset),.bridge_endian_little(1'b0),
        .bridge_addr(address),.bridge_rd(1'b0),.bridge_wr(wr),.bridge_wr_data(data),
        .status_boot_done(1'b1),.status_setup_done(1'b0),.status_running(raw_reset),
        .dataslot_requestread_ack(1'b0),.dataslot_requestread_ok(1'b1),
        .dataslot_requestwrite_ack(1'b0),.dataslot_requestwrite_ok(1'b1),
        .savestate_supported(1'b0),.savestate_start_ack(1'b0),.savestate_load_ack(1'b0),
        .target_dataslot_read_s(1'b0),.target_dataslot_read_48_s(bflags[4]),
        .target_dataslot_write_s(1'b0),.target_dataslot_write_48_s(1'b0),
        .target_dataslot_getfile_s(bflags[1]),.target_dataslot_openfile_s(1'b0),
        .target_dataslot_id_s(bid),.target_dataslot_slotoffset_s(boffset),
        .target_dataslot_slotoffset_48_s(bhi),.target_dataslot_bridgeaddr_s(bbase),
        .target_dataslot_length_s(blength),.target_buffer_param_struct(32'h70000000),
        .target_buffer_resp_struct(response_pointer),.i_clk_sync(clk),
        .supervisor_reset_n(dut.bridge_reset_n),.i_write_strobe(bvalid),.i_request_flag(1'b0),.o_ack_flag(received),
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
    reg offer=0,legacy_offer=0,legacy_busy=0;
    reg [197:0] cp=0,lp=0;
    assign {bid,boffset,bhi,bbase,blength,bflags,bparam,bresp}=bpacket;
    wire rvalid,release_received,bridge_release,stale_release,status_ready;
    wire [31:0] rticket;wire [8:0] rbytes;wire [2:0] rerror;
    reg take=0,release_valid=0;reg [31:0] release_ticket=0;
    wire drain_valid,drain_ready;wire [32:0] drain_message;
    wire drained=drain_valid && drain_message=={owner,owner?accepted_ticket:32'b0} && cidle;
    companion_command_broker #(.BUFFER_BASE(32'h60000000)) broker(pico,sr,legacy_offer,legacy_busy,lp,offer,cp,
     lg,cg,reject,cstrobe,packet,creceived,rvalid && rticket==(owner?accepted_ticket:32'b0),drained,
     busy,owner,accepted,accepted_ticket,exhausted,reserved);
    companion_command_mailbox command_link(pico,sr,clk,dut.bridge_reset_n,cstrobe,packet,reserved,owner,
     creceived,cidle,bvalid,bpacket,bticket,bowner,dut.command_valid,accept_ready);
    wire payload_owned,payload_complete,payload_ready,payload_rejected;wire [8:0] payload_bytes;wire [2:0] payload_error;
    reg [5:0] word_addr=0;wire [31:0] word_data;
    wire local_drained=dut.tstate==0 && raw_done && !dut.target_dataslot_read_48_queue && !dut.command_valid;
    companion_payload_buffer #(.BUFFER_BASE(32'h60000000)) payload(clk,raw_reset,
     dut.command_valid && bowner,blength[8:0],payload_ready,payload_owned,payload_complete,raw_done,raw_error,
     bridge_release,local_drained,wr,address,data,pico,word_addr,word_data,payload_bytes,payload_error,payload_rejected);
    reg legacy_owned=0;
    always @(posedge clk or negedge raw_reset)begin
     if(!raw_reset)legacy_owned<=0;
     else begin
      if(dut.command_valid && !bowner)legacy_owned<=1;
      if(legacy_owned && bridge_release && local_drained)legacy_owned<=0;
     end
    end
    wire owned_bridge=payload_owned || legacy_owned;
    companion_payload_mailbox result_link(clk,dut.bridge_reset_n,pico,sr,owned_bridge,
     bowner?payload_complete:raw_done,bticket,bowner?payload_bytes:9'b0,bowner?payload_error:raw_error,
     status_ready,rvalid,take,rticket,rbytes,rerror,release_valid,release_ticket,release_received,bridge_release,stale_release);
    reg was_owned=0,drain_pending=0;reg [32:0] drain_tag=0;
    wire send_drain=drain_pending && status_ready && local_drained;
    always @(posedge clk or negedge raw_reset)begin
     if(!raw_reset)begin was_owned<=0;drain_pending<=0;drain_tag<=0;end
     else begin
      was_owned<=owned_bridge;
      if(was_owned && !owned_bridge)begin drain_pending<=1;drain_tag<={bowner,bticket};end
      if(send_drain && drain_ready)drain_pending<=0;
      if(dut.command_valid && !accept_ready)$fatal(1,"unready actual acceptance receipt");
     end
    end
    cdc_mailbox #(.WIDTH(33)) drain_link(clk,dut.bridge_reset_n,send_drain,drain_ready,drain_tag,
     pico,sr,drain_valid,!busy,drain_message);
    function automatic [7:0] value(input integer n);value=(n*43+27)&255;endfunction
    integer i,j,k,commands=0,companions=0,stale_count=0;
    always @(posedge clk)if(raw_reset && stale_release)stale_count<=stale_count+1;reg [197:0] expected;
    task run_read(input integer count,input bit legacy,input bit cancel_early,input bit short_read,input [2:0] failcode);
     integer fill;reg [31:0] expected_ticket;
     begin
      wait(!busy && cidle && drain_ready && !drain_valid);@(negedge pico);
      cp={16'h345,32'hfff00001,16'h1234,32'h60000000,32'(count),6'b010000,32'b0,32'b0};lp=cp;
      expected=legacy?lp:cp;expected_ticket=legacy?0:accepted_ticket+1;
      legacy_busy=legacy;legacy_offer=legacy;offer=!legacy;
      @(negedge pico);legacy_offer=0;offer=0;
      wait(dut.target_0[31:16]===16'h636d);wait(accepted);
      if(dut.target_20!==32'h12340345 || dut.target_24!==32'hfff00001 || dut.target_2C!==count || bticket!==expected_ticket || bpacket!==expected)$fatal(1,"tagged actual command params");
      if(rvalid || payload_complete)$fatal(1,"stale new-command completion");
      if(commands==0)begin
       release_ticket=expected_ticket-1;release_valid=1;wait(release_received);
       @(negedge pico);release_valid=0;repeat(3)@(negedge pico);
       if(stale_count!=1 || !owned_bridge || !busy)$fatal(1,"stale release freed actual transfer");
      end
      if(cancel_early)begin release_ticket=expected_ticket;release_valid=1;wait(release_received);@(negedge pico);release_valid=0;
       repeat(4)@(negedge pico);if(!busy || !owned_bridge)$fatal(1,"cancel reused occupied buffer");end
      if(commands%2==0)host_write(32'hf8001000,32'h62750000);
      fill=short_read?count-4:count;
      for(j=0;j<fill;j=j+4)host_write(32'h60000000+j,{value(j),value(j+1),value(j+2),value(j+3)});
      host_write(32'hf8001000,32'h6f6b0000|failcode);wait(rvalid);
      if(rticket!==expected_ticket || rbytes!==(legacy?0:fill) || rerror!==(failcode?failcode:short_read?7:0))$fatal(1,"incoherent actual result");
      if(!legacy && !cancel_early && !short_read && !failcode)for(j=0;j<count;j=j+4)begin
       @(negedge pico);word_addr=j/4;repeat(2)@(negedge pico);
       for(k=0;k<4 && j+k<count;k=k+1)if(word_data[k*8+:8]!==value(j+k))$fatal(1,"actual payload mismatch");
      end
      @(negedge pico);take=1;@(negedge pico);take=0;
      if(!cancel_early)begin
       repeat(3)@(negedge pico);if(!busy || !owned_bridge)$fatal(1,"completion reused buffer");
       release_ticket=expected_ticket;release_valid=1;wait(release_received);@(negedge pico);release_valid=0;
      end
      wait(!busy && cidle && drain_ready && !drain_valid);legacy_busy=0;
      if(stale_release)$fatal(1,"wrong release ticket");commands=commands+1;if(!legacy)companions=companions+1;
     end
    endtask
    initial begin
     repeat(15)@(negedge clk);reset_exit();
     for(i=0;i<12;i=i+1)run_read(i%2?65:256,0,0,0,0);
     run_read(64,1,0,0,0);run_read(64,0,0,1,0);run_read(64,0,0,0,3);run_read(64,0,1,0,0);
     if(commands!=16 || accepted_ticket!=15 || stale_count!=1)$fatal(1,"command/ticket count");
     $display("PASS actual transport chain:16 broker/tagged command/APF FSM/payload/result/release/drain commands, payload bytes, legacy, short/error, cancel before late completion");$finish;
    end
    initial begin #20000000;$display("debug broker=%d target=%d rawdone=%b owned=%b rvalid=%b drain=%b",broker.state,dut.tstate,raw_done,owned_bridge,rvalid,drain_valid);$fatal(1,"chain timeout");end
endmodule
