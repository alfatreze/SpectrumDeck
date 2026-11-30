`timescale 1ns/1ps
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,
 input [31:0] data_a,data_b,input wren_a,wren_b,output [31:0] q_a,q_b);
 assign q_a=0;assign q_b=0;
endmodule
module tb_companion_slot_updates;
 reg bridge=0,cpu=0;always #7 bridge=~bridge;always #71 cpu=~cpu;
 wire reset_n,sr;reset_release release_cpu(cpu,reset_n,sr);
 reg wr=0;reg [31:0] address=0,data=0;
 reg write_strobe=0,poll=0;wire receipt,ack,done;wire [2:0] error;
 wire update;wire [15:0] slot;wire [31:0] size;
 core_bridge_cmd dut(.clk(bridge),.reset_n(reset_n),.bridge_endian_little(1'b0),
  .bridge_addr(address),.bridge_rd(1'b0),.bridge_wr(wr),.bridge_wr_data(data),
  .status_boot_done(1'b1),.status_setup_done(1'b0),.status_running(reset_n),
  .dataslot_requestread_ack(1'b0),.dataslot_requestread_ok(1'b1),
  .dataslot_requestwrite_ack(1'b0),.dataslot_requestwrite_ok(1'b1),
  .savestate_supported(1'b0),.savestate_start_ack(1'b0),.savestate_load_ack(1'b0),
  .target_dataslot_read_s(1'b0),.target_dataslot_read_48_s(1'b1),
  .target_dataslot_write_s(1'b0),.target_dataslot_write_48_s(1'b0),
  .target_dataslot_getfile_s(1'b0),.target_dataslot_openfile_s(1'b0),
  .target_dataslot_id_s(16'h345),.target_dataslot_slotoffset_s(32'h12345678),
  .target_dataslot_slotoffset_48_s(16'habcd),.target_dataslot_bridgeaddr_s(32'h60000000),
  .target_dataslot_length_s(32'd64),.target_buffer_param_struct(32'b0),.target_buffer_resp_struct(32'b0),
  .i_clk_sync(cpu),.supervisor_reset_n(sr),.i_write_strobe(write_strobe),.i_request_flag(poll),
  .o_ack_flag(receipt),.target_dataslot_ack_s(ack),.target_dataslot_done_s(done),.target_dataslot_err_s(error),
  .dataslot_update_s(update),.dataslot_update_id_s(slot),.dataslot_update_size_s(size),
  .datatable_addr(10'b0),.datatable_wren(1'b0),.datatable_data(32'b0));
 wire nv,cv;wire [15:0] ns,cs;wire [31:0] nb,cb;
`ifdef NO_FILTER
 localparam ENABLED=0;
`else
 localparam ENABLED=1;
`endif
 companion_slot_update_router #(.CATALOG_ENABLED(ENABLED),.CATALOG_SLOT(16'h345)) router(
  update,slot,size,nv,ns,nb,cv,cs,cb);
 wire passthrough,disabled_catalog;wire [15:0] pass_slot,unused_slot;wire [31:0] pass_size,unused_size;
 companion_slot_update_router disabled(update,slot,size,passthrough,pass_slot,pass_size,
  disabled_catalog,unused_slot,unused_size);
 reg native_ack=0;
 wire native_pending;wire [15:0] native_id,native_high;wire [31:0] native_bytes;
 native_update_under_test native_latch(cpu,sr,nv,ns,nb,native_ack,native_pending,native_id,native_bytes,native_high);
 integer updates=0,commands=0;reg old_update=0;
 reg [15:0] expected_slot=0;reg [31:0] expected_size=0;
 always @(posedge cpu)if(sr)begin
  poll<=~poll;
  old_update<=update;
  if(passthrough!==update || disabled_catalog || (update && (pass_slot!==slot || pass_size!==size)))$fatal(1,"disabled router changed native behavior");
  if(update)begin
   if(slot!==expected_slot || size!==expected_size)$fatal(1,"update identity/size incoherent");
   if(slot==16'h345)begin
    if(nv || ns || nb || !cv || cs!==slot || cb!==size)$fatal(1,"catalog update leaked to native loader");
   end else if(!nv || cv || ns!==slot || nb!==size || cs || cb)$fatal(1,"native update misrouted");
   if(!old_update)updates=updates+1;
  end else if(nv || cv || ns || nb || cs || cb)$fatal(1,"inactive update exposed stale fields");
 end
 always @(posedge bridge)if(dut.command_valid)commands=commands+1;
 task host_write(input [31:0] a,input [31:0] d);
  begin @(negedge bridge);address=a;data=d;wr=1;
   @(negedge bridge);wr=0;repeat(2)@(negedge bridge);end
 endtask
 task send_update(input [15:0] id,input [31:0] bytes);
  integer before_count;
  begin wait(!update);repeat(30)@(negedge cpu);expected_slot=id;expected_size=bytes;before_count=updates;
   host_write(32'hf8000020,{16'b0,id});host_write(32'hf8000024,bytes);
   host_write(32'hf8000000,32'h434d008a);
   wait(updates==before_count+1);wait(!update);repeat(3)@(negedge cpu);
  end
 endtask
 task clear_native;
  begin @(negedge cpu);native_ack=1;@(negedge cpu);native_ack=0;
   @(negedge cpu);if(native_pending)$fatal(1,"native ACK did not clear pending");end
 endtask
 initial begin
  repeat(15)@(negedge bridge);host_write(32'hf8000000,32'h434d0011);wait(sr);
  send_update(16'h345,173857);if(native_pending)$fatal(1,"catalog reached native pending latch");
  send_update(1,32'hfedcba98);
  if(!native_pending || native_id!=1 || native_bytes!==32'hfedcba98 || native_high)$fatal(1,"native latch fields");
  // Catalog updates cannot replace an unread native disk event.
  send_update(16'h345,0);
  if(!native_pending || native_id!=1 || native_bytes!==32'hfedcba98)$fatal(1,"catalog replaced pending disk metadata");
  clear_native();
  @(negedge cpu);write_strobe=1;wait(receipt);@(negedge cpu);write_strobe=0;
  wait(dut.target_0[31:16]===16'h636d);
  host_write(32'hf8001000,32'h62750000);wait(ack);
  send_update(3,512);if(!native_pending || native_id!=3 || native_bytes!=512)$fatal(1,"update lost during target busy ACK");
  clear_native();send_update(16'h345,64);
  host_write(32'hf8001000,32'h6f6b0003);wait(done && error==3);
  send_update(16'h200,32768);
  if(!native_pending || native_id!=16'h200 || native_bytes!=32768)$fatal(1,"ROM update lost beside target error");
  clear_native();send_update(16'h777,0);
  if(!native_pending || native_id!=16'h777 || native_bytes!=0)$fatal(1,"unknown native slot not preserved");
  // Characterize the original one-entry latch, do not claim an event FIFO.
  send_update(1,1024);
  if(!native_pending || native_id!=1 || native_bytes!=1024)$fatal(1,"original latch overwrite behavior changed");
  clear_native();repeat(40)@(negedge cpu);
  if(updates!=8 || commands!=1)$fatal(1,"update/poll command count %0d/%0d",updates,commands);
  $display("PASS actual APF slot update isolation: 8 coherent updates/1 target command, catalog excludes native handler, pending disk retained across catalog update, busy/error independence, disabled pass-through, original native overwrite characterized; idle polls issue no commands");$finish;
 end
 initial begin #3000000;$fatal(1,"update timeout");end
endmodule
