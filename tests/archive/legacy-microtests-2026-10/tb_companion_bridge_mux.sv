`timescale 1ns/1ps
// Source-derived registered vendor RAM latency model, not vendor primitive.
module mf_datatable(input [9:0] address_a,address_b,input clock_a,clock_b,input [31:0] data_a,data_b,input wren_a,wren_b,output reg [31:0] q_a,q_b);
 reg [31:0] mem[0:255];reg [9:0] address_b_r;
 initial for(integer i=0;i<256;i=i+1)mem[i]=32'ha5000000+i;
 always @(posedge clock_a)begin q_a<=mem[address_a[7:0]];if(wren_a)mem[address_a[7:0]]<=data_a;end
 always @(posedge clock_b)begin address_b_r<=address_b;q_b<=mem[address_b_r[7:0]];if(wren_b)mem[address_b[7:0]]<=data_b;end
endmodule
module tb_companion_bridge_mux;
 reg clk=0;always #5 clk=~clk;
 reg cold=0,wr=0,rd=0,setup=0,submit=0;reg [31:0] address=0,data=0;
 reg front_idle=1;wire cpu_run,admit,cancel,quiescent;
 wire request_run,bridge_life,target_idle,accepted,received,done;
 companion_diagnostic_lifecycle life(clk,cold,request_run,front_idle,cpu_run,admit,cancel,quiescent,clk,cold);wire [197:0] command;
 wire apf_rd,apf_wr;wire [31:0] apf_data,read_data;
 companion_diagnostic_bridge_mux mux(clk,bridge_life,address,rd,wr,apf_data,apf_rd,apf_wr,read_data);
 companion_lifetime_bridge_cmd dut(.diagnostic_lifetime_reset_n(cold),.diagnostic_bridge_reset_n(bridge_life),
  .diagnostic_target_idle(target_idle),.diagnostic_command_accepted(accepted),.diagnostic_command(command),
  .clk(clk),.reset_n(request_run),.bridge_endian_little(1'b0),.bridge_addr(address),.bridge_rd(apf_rd),.bridge_wr(apf_wr),.bridge_rd_data(apf_data),.bridge_wr_data(data),
  .status_boot_done(cold),.status_setup_done(setup),.status_running(cpu_run),
  .dataslot_requestread_ack(1'b0),.dataslot_requestread_ok(1'b1),.dataslot_requestwrite_ack(1'b0),.dataslot_requestwrite_ok(1'b1),
  .savestate_supported(1'b0),.savestate_start_ack(1'b0),.savestate_load_ack(1'b0),
  .target_dataslot_read_s(1'b0),.target_dataslot_read_48_s(1'b1),.target_dataslot_write_s(1'b0),.target_dataslot_write_48_s(1'b0),
  .target_dataslot_getfile_s(1'b0),.target_dataslot_openfile_s(1'b0),.target_dataslot_id_s(16'h345),
  .target_dataslot_slotoffset_s(32'h1234),.target_dataslot_slotoffset_48_s(16'hbaba),.target_dataslot_bridgeaddr_s(32'h60000000),
  .target_dataslot_length_s(32'd64),.target_buffer_param_struct(32'h70000000),.target_buffer_resp_struct(32'b0),
  .i_clk_sync(clk),.supervisor_reset_n(cold),.i_write_strobe(submit),.i_request_flag(1'b0),.o_ack_flag(received),.target_dataslot_done(done),
  .datatable_addr(10'b0),.datatable_wren(1'b0),.datatable_data(32'b0));
 task write(input [31:0] a,d);
  begin @(negedge clk);address=a;data=d;wr=1;@(negedge clk);wr=0;repeat(5)@(negedge clk);end
 endtask
 integer n;reg [31:0] value;
 task read_word(input [31:0] a,output [31:0] result);
  begin
   @(negedge clk);address=a;wr=0;rd=0;repeat(4)@(negedge clk);
   rd=1;@(negedge clk);result=read_data;rd=0;
  end
 endtask
 task expect_word(input [31:0] a,expected);
  begin read_word(a,value);if(value!==expected)$fatal(1,"host read response address=%h got=%h expected=%h",a,value,expected);end
 endtask
 initial begin
  repeat(5)@(negedge clk);cold=1;repeat(5)@(negedge clk);setup=1;
  n=0;value=0;while(value!==32'h636d0140 && n<30)begin read_word(32'hf8001000,value);n=n+1;end
  if(value!==32'h636d0140 || request_run)$fatal(1,"host Ready-to-Run before Exit");
  expect_word(32'hf8001004,32'h20);expect_word(32'hf8001008,32'h40);
  write(32'hf8001000,32'h6f6b0000);setup=0;write(32'hf8000000,32'h434d0011);repeat(20)@(negedge clk);
  if(!request_run || !cpu_run)$fatal(1,"Reset Exit");front_idle=0;
  @(negedge clk);submit=1;n=0;while(!received && n<100)begin @(negedge clk);n=n+1;end
  if(!received)$fatal(1,"receipt");submit=0;
  n=0;value=0;while(value!==32'h636d0181 && n<30)begin read_word(32'hf8001000,value);n=n+1;end
  if(value!==32'h636d0181)$fatal(1,"host read48 command");
  expect_word(32'hf8001020,32'hbaba0345);expect_word(32'hf8001024,32'h1234);
  expect_word(32'hf8001028,32'h60000000);expect_word(32'hf800102c,32'd64);
  // Address may change before the next strobe: response source stays held.
  address=32'hdeadbeef;@(negedge clk);if(read_data!==64)$fatal(1,"held response source changed before next strobe");
  expect_word(32'hf8001030,0);expect_word(32'hf8011020,0);expect_word(32'hf8001021,0);expect_word(32'h10000000,0);
  // Consecutive requests alternate valid/unmapped; selector matches APF data.
  @(negedge clk);rd=1;address=32'hf8001020;@(negedge clk);if(read_data!==32'hbaba0345)$fatal(1,"back-to-back read1");
  address=32'hdeadbeef;@(negedge clk);if(read_data!==0)$fatal(1,"back-to-back mask");
  address=32'hf8001028;@(negedge clk);if(read_data!==32'h60000000)$fatal(1,"back-to-back read2");rd=0;
  write(32'hf8002000,32'h345);write(32'hf8002004,32'd247);
  expect_word(32'hf8002000,32'h345);expect_word(32'hf8002004,32'd247);
  expect_word(32'hf8002380,32'ha50000e0);
  expect_word(32'hf8002100,0);expect_word(32'hf800238c,0);
  write(32'hf8011000,32'h6f6b0000);if(done)$fatal(1,"unmapped write reached APF");
  write(32'hf8001000,32'h62750000);write(32'hf8000000,32'h434d0010);repeat(20)@(negedge clk);
  if(request_run || !cpu_run || !cancel || admit || !bridge_life || done)$fatal(1,"occupied reset");
  expect_word(32'hf8000000,32'h4f4b0000);expect_word(32'hf8001020,32'hbaba0345);
  write(32'hf8001000,32'h6f6b0002);repeat(6)@(negedge clk);if(!done || !target_idle)$fatal(1,"error response drain");
  if(!cpu_run || !cancel)$fatal(1,"local idle mistaken for drain");front_idle=1;repeat(5)@(negedge clk);
  if(cpu_run)$fatal(1,"CPU must stop after drain");
  $display("PASS logical host bridge reads: Ready-to-Run/read48 params/pointers/high48/endian0/held-source/back-to-back/zero-unmapped/write mask/modeled registered table/occupied Reset Enter/error completion");$finish;
 end
endmodule
