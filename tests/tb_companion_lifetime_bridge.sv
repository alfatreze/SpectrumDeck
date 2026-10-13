`timescale 1ns/1ps
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,input [31:0] data_a,data_b,input wren_a,wren_b,output [31:0] q_a,q_b);
 assign q_a=0;assign q_b=0;
endmodule
module tb_companion_lifetime_bridge;
 reg clk=0;always #5 clk=~clk;
 reg cold=0,wr=0,setup=0,submit=0;reg [31:0] address=0,data=0;
 reg front_idle=1;wire cpu_run,admit,cancel,quiescent;
 wire request_run,bridge_life,target_idle,accepted,received,done;
 companion_diagnostic_lifecycle life(clk,cold,request_run,front_idle,cpu_run,admit,cancel,quiescent,clk,cold);wire [197:0] command;
 companion_lifetime_bridge_cmd dut(.diagnostic_lifetime_reset_n(cold),.diagnostic_bridge_reset_n(bridge_life),
  .diagnostic_target_idle(target_idle),.diagnostic_command_accepted(accepted),.diagnostic_command(command),
  .clk(clk),.reset_n(request_run),.bridge_endian_little(1'b0),.bridge_addr(address),.bridge_rd(1'b0),.bridge_wr(wr),.bridge_wr_data(data),
  .status_boot_done(cold),.status_setup_done(setup),.status_running(cpu_run),
  .dataslot_requestread_ack(1'b0),.dataslot_requestread_ok(1'b1),.dataslot_requestwrite_ack(1'b0),.dataslot_requestwrite_ok(1'b1),
  .savestate_supported(1'b0),.savestate_start_ack(1'b0),.savestate_load_ack(1'b0),
  .target_dataslot_read_s(1'b0),.target_dataslot_read_48_s(1'b1),.target_dataslot_write_s(1'b0),.target_dataslot_write_48_s(1'b0),
  .target_dataslot_getfile_s(1'b0),.target_dataslot_openfile_s(1'b0),.target_dataslot_id_s(16'h345),
  .target_dataslot_slotoffset_s(32'h1234),.target_dataslot_slotoffset_48_s(16'b0),.target_dataslot_bridgeaddr_s(32'h60000000),
  .target_dataslot_length_s(32'd64),.target_buffer_param_struct(32'h70000000),.target_buffer_resp_struct(32'b0),
  .i_clk_sync(clk),.supervisor_reset_n(cold),.i_write_strobe(submit),.i_request_flag(1'b0),.o_ack_flag(received),.target_dataslot_done(done),
  .datatable_addr(10'b0),.datatable_wren(1'b0),.datatable_data(32'b0));
 task write(input [31:0] a,d);
  begin @(negedge clk);address=a;data=d;wr=1;@(negedge clk);wr=0;repeat(5)@(negedge clk);end
 endtask
 integer n;
 initial begin
  repeat(5)@(negedge clk);cold=1;repeat(5)@(negedge clk);setup=1;
  n=0;while(dut.target_0!==32'h636d0140 && n<100)begin @(negedge clk);n=n+1;end
  if(dut.target_0!==32'h636d0140 || request_run)$fatal(1,"Ready-to-Run must precede Reset Exit");
  write(32'hf8001000,32'h6f6b0000);setup=0;write(32'hf8000000,32'h434d0011);
  repeat(20)@(negedge clk);
  if(!request_run || !bridge_life || !cpu_run || !admit)$fatal(1,"Reset Exit");
  front_idle=0;
  @(negedge clk);submit=1;n=0;while(!received && n<100)begin @(negedge clk);n=n+1;end
  if(!received)$fatal(1,"command receipt");submit=0;
  n=0;while(dut.target_0!==32'h636d0181 && n<100)begin @(negedge clk);n=n+1;end
  if(dut.target_0!==32'h636d0181)$fatal(1,"read48 issue");
  write(32'hf8001000,32'h62750000);
  write(32'hf8000000,32'h434d0010);repeat(20)@(negedge clk);
  if(request_run || !bridge_life || target_idle || done || !cpu_run || !cancel || admit || dut.tstate!==dut.TARG_ST_WAITRESULT_DSO)$fatal(1,"Reset Enter erased occupied target");
  write(32'hf8000000,32'h434d0011);
  repeat(20)@(negedge clk);
  if(!request_run || !bridge_life || done || target_idle || !cancel || admit)$fatal(1,"early Exit reused target");
  write(32'hf8001000,32'h6f6b0000);repeat(5)@(negedge clk);
  if(!done || !target_idle)$fatal(1,"late result lost");
  repeat(20)@(negedge clk);if(!cpu_run || !cancel || admit)$fatal(1,"local idle mistaken for complete drain");
  front_idle=1;@(negedge clk);if(cpu_run)$fatal(1,"CPU reset must wait full drain");
  repeat(20)@(negedge clk);if(!cpu_run || !admit)$fatal(1,"drained restart");
  $display("PASS actual APF lifecycle bridge: Ready-to-Run before Exit, read48 receipt, occupied Enter/early Exit retain target, late completion observed");$finish;
 end
endmodule
