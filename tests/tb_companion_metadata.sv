`timescale 1ns/1ps
// Port A has registered output; port B has registered address and output.
// Source-derived latency model, not Intel primitive simulation.
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,input [31:0] data_a,data_b,input wren_a,wren_b,output reg [31:0] q_a,q_b);
 reg [31:0] mem[0:255];reg [7:0] b_address;integer i;
 initial begin b_address=0;q_a=0;q_b=0;for(i=0;i<256;i=i+1)mem[i]=0;end
 always @(posedge clock_a)begin if(wren_a)mem[address_a[7:0]]<=data_a;q_a<=mem[address_a[7:0]];end
 always @(posedge clock_b)begin b_address<=address_b[7:0];if(wren_b)mem[address_b[7:0]]<=data_b;q_b<=mem[b_address];end
endmodule
module tb_companion_metadata;
 reg clk=0;always #5 clk=~clk;
 reg cpu_clk=0,cpu_clock_running=1;always #13 if(cpu_clock_running)cpu_clk=~cpu_clk;else cpu_clk=0;
 reg cold=0,wr=0,setup=0,submit=0,cpu_run=0;reg [31:0] address=0,data=0;
 wire request_run,bridge_life,target_idle,accepted,received,done;wire [197:0] command;
 wire [9:0] table_address;wire [31:0] table_q;wire allcomplete,table_write,update_event;
 wire [15:0] update_id;wire [31:0] update_size;wire changed,resolved,present,duplicate;
 wire [47:0] size_bytes;wire [31:0] epoch;
 reg bus_valid=0;reg [7:0] bus_address=0;
 wire bus_ready,bus_error;wire [31:0] bus_data;
 wire cpu_resolved,cpu_present,cpu_duplicate;wire [47:0] cpu_size_bytes;wire [31:0] cpu_epoch;
 companion_diagnostic_catalog_metadata #(.SLOT_CONFIGURED(1),.CATALOG_SLOT(16'h345)) service(
 .bridge_clk(clk),.bridge_reset_n(cold),.allcomplete(allcomplete),.table_write(table_write),.slot_update(update_event),
 .update_id(update_id),.update_size(update_size),.table_address(table_address),.table_q(table_q),
 .cpu_clk(cpu_clk),.cpu_reset_n(cold),.bus_selected(1'b1),.bus_valid(bus_valid),.bus_address(bus_address),
 .bus_write_strobes(4'b0),.bus_ready(bus_ready),.bus_error(bus_error),.bus_read_data(bus_data),.cpu_resolved(cpu_resolved),.cpu_present(cpu_present),
 .cpu_duplicate(cpu_duplicate),.cpu_size_bytes(cpu_size_bytes),.cpu_epoch(cpu_epoch));
 assign changed=service.changed;assign resolved=service.resolved;assign present=service.present;
 assign duplicate=service.duplicate;assign size_bytes=service.size_bytes;assign epoch=service.epoch;
 wire disabled_resolved;
 companion_diagnostic_catalog_metadata disabled(.bridge_clk(clk),.bridge_reset_n(cold),
 .allcomplete(allcomplete),.table_write(table_write),.slot_update(update_event),.update_id(update_id),.update_size(update_size),
 .table_q(table_q),.cpu_clk(cpu_clk),.cpu_reset_n(cold),.cpu_resolved(disabled_resolved));
 always @(negedge clk)if(cold && disabled_resolved)$fatal(1,"default slot allocation enabled");
 companion_metadata_bridge_cmd dut(.diagnostic_lifetime_reset_n(cold),.diagnostic_bridge_reset_n(bridge_life),
  .diagnostic_target_idle(target_idle),.diagnostic_command_accepted(accepted),.diagnostic_command(command),
  .clk(clk),.reset_n(request_run),.bridge_endian_little(1'b0),.bridge_addr(address),.bridge_rd(1'b0),.bridge_wr(wr),.bridge_wr_data(data),
  .status_boot_done(cold),.status_setup_done(setup),.status_running(cpu_run),
  .dataslot_requestread_ack(1'b0),.dataslot_requestread_ok(1'b1),.dataslot_requestwrite_ack(1'b1),.dataslot_requestwrite_ok(1'b1),
  .savestate_supported(1'b0),.savestate_start_ack(1'b0),.savestate_load_ack(1'b0),
  .target_dataslot_read_s(1'b0),.target_dataslot_read_48_s(1'b1),.target_dataslot_write_s(1'b0),.target_dataslot_write_48_s(1'b0),
  .target_dataslot_getfile_s(1'b0),.target_dataslot_openfile_s(1'b0),.target_dataslot_id_s(16'h345),
  .target_dataslot_slotoffset_s(32'h1234),.target_dataslot_slotoffset_48_s(16'b0),.target_dataslot_bridgeaddr_s(32'h60000000),
  .target_dataslot_length_s(32'd64),.target_buffer_param_struct(32'h70000000),.target_buffer_resp_struct(32'b0),
  .i_clk_sync(clk),.supervisor_reset_n(cold),.i_write_strobe(submit),.i_request_flag(1'b0),.o_ack_flag(received),.target_dataslot_done(done),
  .datatable_addr(table_address),.datatable_wren(1'b0),.datatable_data(32'b0),.datatable_q(table_q),.dataslot_allcomplete(allcomplete),
 .diagnostic_slot_update(update_event),.diagnostic_slot_id(update_id),.diagnostic_slot_size(update_size),.diagnostic_table_write(table_write)); task write(input [31:0] a,d);
  begin @(negedge clk);address=a;data=d;wr=1;@(negedge clk);wr=0;repeat(5)@(negedge clk);end
 endtask
 task cpu_read(input [7:0] a,input [31:0] expected);
 begin @(negedge cpu_clk);bus_address=a;bus_valid=1;@(negedge cpu_clk);
 if(!bus_ready || bus_error || bus_data!==expected)$fatal(1,"APF metadata CPU register %h",a);
 bus_valid=0;@(negedge cpu_clk);end endtask
 integer n;reg [31:0] before_epoch;
 task wait_scan;
 begin n=0;while(!resolved && n<500)begin @(negedge clk);n=n+1;end
 if(!resolved)$fatal(1,"scan did not complete");repeat(50)@(negedge clk);end endtask
 task update(input [15:0] id,input [31:0] size);
 begin write(32'hf8000020,{16'b0,id});write(32'hf8000024,size);write(32'hf8000000,32'h434d008a);end endtask
 initial begin
 repeat(5)@(negedge clk);cold=1;repeat(10)@(negedge clk);
 if(resolved || cpu_resolved)$fatal(1,"metadata ready before allcomplete");
 // Acquire the last entry via real host writes; no table metadata acquisition seed.
 write(32'hf80020f8,32'h00010345);write(32'hf80020fc,32'h12345678);
 write(32'hf8000000,32'h434d008f);wait_scan;
 if(!present || duplicate || size_bytes!==48'h000112345678 || cpu_size_bytes!==size_bytes)$fatal(1,"cold48 metadata");
 cpu_read(16,1);cpu_read(0,11);cpu_read(4,cpu_epoch);cpu_read(8,32'h12345678);cpu_read(12,1);
 before_epoch=epoch;update(16'h345,32'd247);repeat(60)@(negedge clk);
 if(epoch!=before_epoch+1 || size_bytes!=247 || cpu_epoch!=epoch)$fatal(1,"runtime metadata");
 before_epoch=epoch;update(16'h345,32'd247);repeat(60)@(negedge clk);
 if(epoch!=before_epoch+1 || cpu_epoch!=epoch)$fatal(1,"identical reload epoch lost");
 before_epoch=epoch;update(16'h999,32'd99);repeat(60)@(negedge clk);
 if(epoch!=before_epoch || size_bytes!=247)$fatal(1,"unrelated reload");
 update(16'h345,0);repeat(60)@(negedge clk);
 if(!present || !resolved || size_bytes!=0 || cpu_size_bytes!=0)$fatal(1,"zero sized slot");
 // Runtime update preempts an in-progress scan and cannot be overwritten by it.
 write(32'hf80020fc,32'd500);update(16'h345,32'd800);repeat(300)@(negedge clk);
 if(size_bytes!=800 || cpu_size_bytes!=800)$fatal(1,"stale scan overwrote reload");
 // Duplicate configured IDs are resolved but rejected as unusable size zero.
 write(32'hf8002000,32'h00000345);write(32'hf8002004,32'd100);wait_scan;
 if(!duplicate || !cpu_duplicate || size_bytes!=0)$fatal(1,"duplicate slot accepted");
 write(32'hf8002000,32'h00000999);write(32'hf80020f8,32'h00000998);wait_scan;
 if(present || cpu_present || size_bytes!=0)$fatal(1,"missing slot accepted");
 write(32'hf80020f8,32'h00000345);wait_scan;
 if(!present || size_bytes!=500)$fatal(1,"rescan recovery");
 // While CPU clock is stopped, latest metadata survives mailbox backpressure.
 @(negedge cpu_clk);cpu_clock_running=0;
 update(16'h345,32'd901);update(16'h345,32'd902);update(16'h345,32'd903);
 repeat(20)@(negedge clk);cpu_clock_running=1;repeat(150)@(negedge clk);
 if(cpu_size_bytes!=903 || cpu_epoch!=epoch)$fatal(1,"latest snapshot lost during stopped CPU");
 // Real 0082 clears allcomplete; an old resolved snapshot must be revoked.
 write(32'hf8000000,32'h434d0082);repeat(60)@(negedge clk);
 if(allcomplete || resolved || cpu_resolved)$fatal(1,"reload retained stale cold metadata");
 write(32'hf8000000,32'h434d008f);wait_scan;
 if(size_bytes!=500 || cpu_size_bytes!=500)$fatal(1,"second cold scan failed");
 // Joint cold reset clears both domains, without assigning this to local cancel.
 @(negedge clk);cold=0;repeat(5)@(negedge clk);
 if(resolved || cpu_resolved || epoch || cpu_epoch)$fatal(1,"joint reset metadata");
 $display("PASS actual APF metadata: cold48 last slot, identical runtime epochs, unrelated/zero, scan preemption, duplicate/missing/recovery, coherent stopped-clock latest snapshot, cold reload/reset");$finish;
 end
 initial begin #100000;$fatal(1,"timeout");end
endmodule
