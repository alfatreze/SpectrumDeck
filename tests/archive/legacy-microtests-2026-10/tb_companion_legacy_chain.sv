`timescale 1ns/1ps
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,
 input [31:0] data_a,data_b,input wren_a,wren_b,output [31:0] q_a,q_b);
 assign q_a=0;assign q_b=0;
endmodule
module tb_companion_legacy_chain;
 reg bridge=0,cpu=0;always #7 bridge=~bridge;always #71 cpu=~cpu;
 wire reset_n,sr,bridge_reset,target_idle,actual_accept;wire [197:0] actual_packet;
 reset_release release_cpu(cpu,reset_n,sr);
 reg host_wr=0;reg [31:0] host_addr=0,host_data=0;reg host_finished=0;
 reg request=0,stall=0,cpu_ack=0;reg [31:0] size=0;reg [47:0] start_offset=0;
 reg [15:0] slot=16'h100;
 wire loader_strobe,loader_wr,complete,download,received,lack,ldone;
 wire [2:0] lerror,io_error;wire [4:0] state;wire [7:0] byte_data;
 wire [31:0] io_addr,block_length,block_offset;wire [15:0] block_high;
 ioctl_under_test loader(.clk(cpu),.pico_reset_n(sr),.ioctl_download_req(request),
  .ioctl_size_req(size),.requested_offset(start_offset),.ioctl_wait(stall),
  .pico_ioctl_complete_ack(cpu_ack),.o_ack_flag(received),.target_dataslot_ack_s(lack),
  .target_dataslot_done_s(ldone),.target_dataslot_err_s(lerror),.bridge_wstrb(loader_strobe),
  .ioctl_wr(loader_wr),.ioctl_complete(complete),.ioctl_download(download),.ioctl_addr(io_addr),
  .target_dataslot_length(block_length),.target_dataslot_slotoffset(block_offset),
  .target_dataslot_slotoffset_48(block_high),.ioctl_error(io_error),.ioctl_state(state),
  .ioctl_dout(byte_data),.clk_74a(bridge),.bridge_wr(host_wr),.bridge_addr(host_addr),
  .bridge_wr_data(host_data),.ioctl_id_req(slot));
 wire [197:0] loader_packet={loader.target_dataslot_id,block_offset,block_high,
  loader.target_dataslot_bridgeaddr,block_length,loader.target_dataslot_read,
  loader.target_dataslot_read_48,loader.target_dataslot_write,loader.target_dataslot_write_48,
  loader.target_dataslot_getfile,loader.target_dataslot_openfile,
  loader.target_buffer_param_struct,loader.target_buffer_resp_struct};
 wire lg,cg,reject,busy,accepted,exhausted,legacy_busy,legacy_offer,legacy_active;
 wire [197:0] legacy_packet,bpacket;wire [31:0] accepted_ticket,bticket;
 wire legacy_take,legacy_release;wire [31:0] legacy_release_ticket;
 wire rvalid,release_received,stale_release,cidle,drain_ready,drain_valid,owned,payload_complete;
 wire [31:0] rticket;wire [8:0] rbytes;wire [2:0] rerror;
 wire bvalid,bowner;wire [15:0] bid,bhi;wire [31:0] boffset,bbase,blength,bparam,bresp;wire [5:0] bflags;
 reg co=0,ctake=0,crelease=0;reg [31:0] crelease_ticket=0;
 wire [197:0] cp={16'h345,32'h76543210,16'h4321,32'h60000000,32'd64,6'b010000,64'b0};
 reg [5:0] word_addr=0;wire [31:0] word_data;
 wire lifetime=request || state!=0 || download || complete;
 companion_legacy_command_adapter adapter(cpu,sr,loader_strobe,loader_packet,lifetime,
  legacy_busy,legacy_offer,legacy_packet,lg,accepted,busy,received,lack,ldone,lerror,
  rvalid,rticket,rerror,legacy_take,legacy_release,release_received,legacy_release_ticket,legacy_active);
`ifdef EARLY_RELEASE
 wire admission_busy=loader_strobe || legacy_active;
`else
 wire admission_busy=legacy_busy;
`endif
 assign {bid,boffset,bhi,bbase,blength,bflags,bparam,bresp}=bpacket;
 wire raw_done;wire [2:0] raw_error;
 companion_core_bridge_cmd dut(.diagnostic_command_accepted(actual_accept),.diagnostic_command(actual_packet),
  .diagnostic_bridge_reset_n(bridge_reset),.diagnostic_target_idle(target_idle),
  .clk(bridge),.reset_n(reset_n),.bridge_endian_little(1'b0),.bridge_addr(host_addr),
  .bridge_rd(1'b0),.bridge_wr(host_wr),.bridge_wr_data(host_data),.status_boot_done(1'b1),
  .status_setup_done(1'b0),.status_running(reset_n),.dataslot_requestread_ack(1'b0),
  .dataslot_requestread_ok(1'b1),.dataslot_requestwrite_ack(1'b0),.dataslot_requestwrite_ok(1'b1),
  .savestate_supported(1'b0),.savestate_start_ack(1'b0),.savestate_load_ack(1'b0),
  .target_dataslot_read_s(bflags[5]),.target_dataslot_read_48_s(bflags[4]),
  .target_dataslot_write_s(bflags[3]),.target_dataslot_write_48_s(bflags[2]),
  .target_dataslot_getfile_s(bflags[1]),.target_dataslot_openfile_s(bflags[0]),
  .target_dataslot_id_s(bid),.target_dataslot_slotoffset_s(boffset),.target_dataslot_slotoffset_48_s(bhi),
  .target_dataslot_bridgeaddr_s(bbase),.target_dataslot_length_s(blength),
  .target_buffer_param_struct(bparam),.target_buffer_resp_struct(bresp),
  .i_clk_sync(bridge),.supervisor_reset_n(bridge_reset),.i_write_strobe(bvalid),.i_request_flag(1'b0),
  .target_dataslot_done(raw_done),.target_dataslot_err(raw_error),
  .datatable_addr(10'b0),.datatable_wren(1'b0),.datatable_data(32'b0));
 companion_transport_control #(.BUFFER_BASE(32'h60000000)) transport(
  .supervisor_clk(cpu),.supervisor_reset_n(sr),.bridge_clk(bridge),.bridge_reset_n(bridge_reset),
  .legacy_offer(legacy_offer),.legacy_busy(admission_busy),.legacy_packet(legacy_packet),
  .companion_offer(co),.companion_packet(cp),.legacy_grant(lg),.companion_grant(cg),.companion_rejected(reject),
  .busy(busy),.accepted(accepted),.accepted_ticket(accepted_ticket),.ticket_exhausted(exhausted),
  .bridge_strobe(bvalid),.bridge_packet(bpacket),.bridge_accepted(actual_accept),.bridge_accepted_packet(actual_packet),
  .bridge_target_idle(target_idle),.bridge_done(raw_done),.bridge_error(raw_error),.host_finished(host_finished),
  .bridge_wr(host_wr),.bridge_addr(host_addr),.bridge_wr_data(host_data),.cpu_word_addr(word_addr),.cpu_word_data(word_data),
  .result_valid(rvalid),.result_take(legacy_take || ctake),.result_ticket(rticket),.result_bytes(rbytes),.result_error(rerror),
  .release_valid(legacy_release || crelease),.release_ticket(crelease?crelease_ticket:legacy_release_ticket),
  .release_received(release_received),.stale_release(stale_release),.command_idle(cidle),
  .drain_ready(drain_ready),.drain_valid(drain_valid),.bridge_owned(owned),.payload_complete(payload_complete),
  .bridge_ticket(bticket),.bridge_companion(bowner));
 task host_write(input [31:0] a,input [31:0] d);
  begin @(negedge bridge);host_addr=a;host_data=d;host_wr=1;
   @(negedge bridge);host_wr=0;repeat(2)@(negedge bridge);end
 endtask
 function automatic [7:0] value(input integer n);value=(n*43+27)&255;endfunction
 integer commands=0,legacy_commands=0,companion_commands=0,bytes_seen=0;
 reg old_wr=0,lifetime_at_grant=0;reg [2:0] host_failure=0;reg [47:0] file_base=0;
 always @(posedge cpu)if(sr)begin
  old_wr<=loader_wr;
  // Grant is registered: compare the lifetime at the decision edge, not a
  // legitimate new legacy request arriving after companion reservation.
  lifetime_at_grant<=lifetime;
  if(cg && lifetime_at_grant)$fatal(1,"companion admitted before legacy consumption/CPU ACK");
  if(stale_release)$fatal(1,"wrong release routed");
  if(loader_wr && !old_wr)begin
   if(io_addr!==bytes_seen || byte_data!==value(bytes_seen))$fatal(1,"legacy byte scoreboard mismatch addr=%h data=%h expected=%h",io_addr,byte_data,value(bytes_seen));
   bytes_seen=bytes_seen+1;
  end
 end
 always @(posedge bridge)if(actual_accept)begin
  if(actual_packet!==bpacket)$fatal(1,"accepted descriptor mismatch");
  if(bowner)companion_commands=companion_commands+1;else legacy_commands=legacy_commands+1;
 end
 // Emulated host. host_finished is a current-command/no-further-write contract.
 integer n,base;reg [31:0] host_count;reg [15:0] opcode;
 initial begin
  wait(sr);
  forever begin
   wait(dut.target_0[31:16]===16'h636d);
   host_finished=0;opcode=dut.target_0[15:0];host_count=dut.target_2C;
   if(opcode==16'h0190)begin
    if(dut.target_24!==32'h70000000)$fatal(1,"filename response pointer changed");
    host_write(32'h70000000,32'h66696c65);
   end else begin
    if(opcode!==16'h0180 && opcode!==16'h0181)$fatal(1,"unexpected APF opcode");
    if(dut.target_28!==32'h60000000)$fatal(1,"wrong payload window");
    base=bowner?0:48'({dut.target_20[31:16],dut.target_24}-file_base);
    if(!host_failure)for(n=0;n<host_count;n=n+4)
     host_write(32'h60000000+n,{value(base+n),value(base+n+1),value(base+n+2),value(base+n+3)});
   end
   host_write(32'hf8001000,32'h6f6b0000|{29'b0,host_failure});
   commands=commands+1;
   // Deliberately delay no-late-write assertion beyond the result publication.
   repeat(24)@(negedge cpu);host_finished=1;
   wait(dut.target_0[31:16]!==16'h636d);
  end
 end
 task finish_loader(input integer count,input [2:0] fail);
  begin wait(complete);@(negedge cpu);
   if(bytes_seen!=count || io_error!==fail)$fatal(1,"loader completion bytes/error");
   repeat(11)@(negedge cpu);
   cpu_ack=1;wait(state==0);@(negedge cpu);cpu_ack=0;
  end
 endtask
 task run_loader(input [31:0] count,input [47:0] at,input [15:0] id,input [2:0] fail);
  begin wait(!busy && !legacy_active && state==0);@(negedge cpu);
   bytes_seen=0;size=count;start_offset=at;file_base=at;slot=id;host_failure=fail;request=1;
   @(negedge cpu);request=0;
  end
 endtask
 initial begin
  repeat(15)@(negedge bridge);host_write(32'hf8000000,32'h434d0011);wait(sr);
  run_loader(1025,48'h1234fffffffa,16'h100,0);
  wait(state==6);@(negedge cpu);co=1;stall=1;
  repeat(60)@(negedge cpu);if(state!=6)$fatal(1,"stall lost");stall=0;
  finish_loader(1025,0);
  wait(cg);@(negedge cpu);co=0;
  // Queue a new real loader command while companion acceptance/result is pending.
  bytes_seen=0;size=7;start_offset=48'h234500000010;file_base=start_offset;slot=16'h100;
  request=1;@(negedge cpu);request=0;wait(state==2);
  wait(rvalid && rticket!=0);@(negedge cpu);
  if(ldone || lack || received || io_error)$fatal(1,"companion result leaked into pending legacy request");
  if(rbytes!=64 || rerror || lerror)$fatal(1,"companion result corrupted legacy status");
  for(integer k=0;k<16;k=k+1)begin
   word_addr=k;repeat(2)@(negedge cpu);
   for(integer b=0;b<4;b=b+1)if(word_data[b*8+:8]!==value(k*4+b))$fatal(1,"companion private byte mismatch");
  end
  ctake=1;@(negedge cpu);ctake=0;crelease_ticket=rticket;crelease=1;
  wait(release_received);@(negedge cpu);crelease=0;
  finish_loader(7,0);wait(!busy && !legacy_active);
  run_loader(64,48'h000100000002,16'h100,3);finish_loader(0,3);
  run_loader(0,0,16'h100,0);finish_loader(0,0);
  run_loader(0,48'h0000ffffffff,16'h100,0);finish_loader(0,0);
  run_loader(5,0,16'h200,0);finish_loader(5,0);
  wait(!busy && !legacy_active);
  if(commands!=7 || legacy_commands!=6 || companion_commands!=1 || accepted_ticket!=1)$fatal(1,"command coverage %0d/%0d/%0d",commands,legacy_commands,companion_commands);
  $display("PASS actual legacy/APF broker chain: 6 legacy commands/1 companion; 1024+1 block/carry, stalled bytes, CPU ACK exclusion, legacy queued behind companion/no status leakage, error, zero-size, filename and ROM0180, 64 companion bytes");$finish;
 end
 initial begin #20000000;$display("debug state=%d active=%b pending=%b busy=%b broker=%d result=%b done=%b commands=%0d bytes=%0d",state,legacy_active,legacy_offer,busy,transport.broker.state,rvalid,ldone,commands,bytes_seen);$fatal(1,"timeout");end
endmodule
