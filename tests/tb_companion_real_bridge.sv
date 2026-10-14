`timescale 1ns/1ps
module tb_companion_real_bridge;
 reg clk=0;always #7 clk=~clk;
 reg ss=0,host_drive=1,host_clock=0,host_mosi=0,host_miso=0;
 tri1 spi_clock,spi_mosi,spi_miso;
 assign spi_clock=host_drive?host_clock:1'bz;
 assign spi_mosi=host_drive?host_mosi:1'bz;
 assign spi_miso=host_drive?host_miso:1'bz;
 wire [31:0] address,write_data;wire address_valid,read_strobe,write_strobe;
 reg [31:0] read_data=32'h13572468;
 io_bridge_peripheral dut(clk,1'b1,1'b0,address,address_valid,read_strobe,read_data,write_strobe,write_data,spi_mosi,spi_miso,spi_clock,ss);
 integer half_period=21,phase=0,writes=0,reads=0,consumed=0,poisons=0;
 integer rate_index,phase_index,pattern;
 reg expect_write=0;reg [31:0] expected_address,expected_data,buffered=32'h13572468,got;
 reg [31:0] response;integer remaining=0;
 real byte_time=-1000,min_consume_age=1000000;
 // Observe actual receiver byte assignments; no FSM/register acquisition seed.
 always @(posedge spi_clock)if(!ss && dut.rx_latch_idx==3)byte_time=$realtime;
 always @(posedge clk)begin
  if(write_strobe)begin
   if(!expect_write || address!==expected_address || write_data!==expected_data)$fatal(1,"serial write scoreboard addr=%h data=%h",address,write_data);
   writes=writes+1;expect_write=0;
  end
  if(read_strobe)begin response=address^32'ha5c39b7d;remaining=12;reads=reads+1;end
  else if(remaining>0)begin remaining=remaining-1;if(remaining==0)read_data<=response;end
  if(dut.rx_byte_done_r_2 && (dut.state==9 || dut.state==6))begin
   if($realtime-byte_time<5*14)$fatal(1,"SPI byte consumed before synchronized trigger pipeline");
   if($realtime-byte_time<min_consume_age)min_consume_age=$realtime-byte_time;
   consumed=consumed+1;
  end
 end
 // Model an uncertain early sample independently of the serial host data.
 // Late poisoning is a negative probe of the last sample used by the FSM.
 reg forced_sample=0;
 always @(negedge clk)begin
  if(forced_sample)begin release dut.rx_byte_1;forced_sample=0;end
`ifdef EARLY_SAMPLE_POISON
  if(!ss && $realtime-byte_time>=0 && $realtime-byte_time<14)begin force dut.rx_byte_1=8'hxx;forced_sample=1;poisons=poisons+1;end
`endif
`ifdef LATE_SAMPLE_POISON
  if(!ss && dut.rx_byte_done_r_1 && (dut.state==9 || dut.state==6))begin force dut.rx_byte_1=8'hxx;forced_sample=1;poisons=poisons+1;end
`endif
 end
 task send_byte(input [7:0] value);
 integer bit_index;
 begin
  for(bit_index=7;bit_index>0;bit_index=bit_index-2)begin
   host_clock=0;host_mosi=value[bit_index];host_miso=value[bit_index-1];
   #(half_period);host_clock=1;#(half_period);
  end
 end endtask
 task start_transaction(input [31:0] a);
 begin
  ss=1;host_drive=1;host_clock=0;repeat(12)@(negedge clk);
  #(phase);ss=0;repeat(8)@(negedge clk);#(phase);
  send_byte(a[31:24]);send_byte(a[23:16]);send_byte(a[15:8]);send_byte(a[7:0]);
 end endtask
 task write_word(input [31:0] a,d);
 integer before_count;
 begin
  expected_address=a;expected_data=d;expect_write=1;before_count=writes;
  start_transaction(a|1);
  send_byte(d[31:24]);send_byte(d[23:16]);send_byte(d[15:8]);send_byte(d[7:0]);
  repeat(14)@(negedge clk);
  if(writes!=before_count+1 || expect_write)$fatal(1,"missing serial write state=%0d addr=%h addressbytes=%0d databytes=%0d consumed=%0d rx=%h",dut.state,address,dut.addr_cnt,dut.data_cnt,consumed,dut.rx_byte_2);
  ss=1;repeat(12)@(negedge clk);
 end endtask
 task read_word(input [31:0] a);
 integer pair_index;
 begin
  start_transaction(a);host_drive=0;got=0;
  for(pair_index=0;pair_index<16;pair_index=pair_index+1)begin
   @(negedge spi_clock);@(posedge spi_clock);#1;got={got[29:0],spi_mosi,spi_miso};
  end
  if(got!==buffered)$fatal(1,"serial buffered read scoreboard expected=%h got=%h",buffered,got);
  buffered=a^32'ha5c39b7d;
  repeat(16)@(negedge clk);ss=1;repeat(12)@(negedge clk);
 end endtask
 initial begin
  #1;ss=1; // Explicit host select assertion edge resets the actual RX process.
  repeat(20)@(negedge clk);
  for(rate_index=0;rate_index<3;rate_index=rate_index+1)begin
   case(rate_index)0:half_period=21;1:half_period=35;2:half_period=63;endcase
   for(phase_index=0;phase_index<7;phase_index=phase_index+1)begin
    phase=phase_index*2;
    for(pattern=0;pattern<4;pattern=pattern+1)
     write_word(32'h60000000+4*pattern,32'h91a3c507^(32'h01030507*pattern)^(rate_index<<20)^phase_index);
    read_word(32'h1000+phase_index*4);read_word(32'h2000+phase_index*4);
   end
  end
  if(writes!=84 || reads!=42 || consumed!=840)$fatal(1,"serial coverage counts %0d/%0d/%0d",writes,reads,consumed);
  $display("PASS real SPI:84 writes/42 buffered reads/840 consumed bytes,3 ideal rates/7phases,12cycle response delay, minconsume=%0.3fns poison=%0d",min_consume_age,poisons);$finish;
 end
 initial begin #3000000;$fatal(1,"serial fixture timeout");end
endmodule
