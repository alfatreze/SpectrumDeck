`timescale 1ns/1ps
module tb_bridge_buffer;
 reg clk_sys=0,clk=0,clk_74a=0;
 always #5 clk_sys=~clk_sys;
 always #80 clk=~clk;
 always #7 clk_74a=~clk_74a;
 reg resetn=0,request=0,wait_req=0,done=0,ack=0,bridge_wr=0;
 reg [31:0] size=0,bridge_addr=0,bridge_wr_data=0;
 reg [47:0] offset=0;
 reg [2:0] error=0;
 wire wr,complete,download;wire [31:0] addr,length,low;
 wire [15:0] high;wire [2:0] result;wire [4:0] state;wire [7:0] data;
 ioctl_buffer_under_test dut(.clk(clk),.clk_sys(clk_sys),.clk_74a(clk_74a),.bridge_wr(bridge_wr),.bridge_addr(bridge_addr),.bridge_wr_data(bridge_wr_data),
 .pico_reset_n(resetn),.ioctl_download_req(request),.ioctl_size_req(size),.requested_offset(offset),
 .ioctl_wait(wait_req),.pico_ioctl_complete_ack(ack),.o_ack_flag(1'b1),.target_dataslot_ack_s(done),.target_dataslot_done_s(done),.target_dataslot_err_s(error),
 .bridge_wstrb(),.ioctl_wr(wr),.ioctl_complete(complete),.ioctl_download(download),.ioctl_addr(addr),.target_dataslot_length(length),.target_dataslot_slotoffset(low),.target_dataslot_slotoffset_48(high),.ioctl_error(result),.ioctl_state(state),.ioctl_dout(data));
 function automatic [7:0] value(input integer n);value=((n*73)^(n>>3)^8'ha7)&255;endfunction
 integer sent=0,blocks=0,cycles=0;reg previous_wr=0;
 always @(negedge clk) begin
  cycles=cycles+1;if(cycles>100000)$fatal(1,"timeout");
  if(resetn && wr && !previous_wr)begin
   if(addr!==sent || data!==value(sent))$fatal(1,"wrong byte index=%0d addr=%0d value=%h expected=%h",sent,addr,data,value(sent));
   sent=sent+1;
  end
  previous_wr=wr;
 end
 task automatic fill_block;
  integer j,base;reg [31:0] word;
  begin
   base=sent;
   if({high,low}!==offset+base)$fatal(1,"wrong 48-bit file offset");
   for(j=0;j<length;j=j+4)begin
    word={value(base+j),value(base+j+1),value(base+j+2),value(base+j+3)};
    @(negedge clk_74a);bridge_addr=32'h60000000+j;bridge_wr_data=word;bridge_wr=1;
   end
   @(negedge clk_74a);bridge_wr=0;
   @(negedge clk);done=1;
   wait(state==5 || state==10);@(negedge clk);done=0;blocks=blocks+1;
  end
 endtask
 task automatic run_case(input integer count,input [2:0] failcode);
  integer start_blocks;
  begin
   @(negedge clk);resetn=0;request=0;done=0;ack=0;wait_req=0;
   repeat(3)@(negedge clk);resetn=1;sent=0;previous_wr=0;size=count;error=failcode;offset=48'h0001fffffff0;start_blocks=blocks;
   @(negedge clk);request=1;
   fork
    begin
     while(!complete)begin
      @(negedge clk);
      if(state==3 && !done)fill_block();
     end
    end
    begin
     // Stall through word boundaries and while the write strobe is held.
     while(!complete)begin
      repeat(17)@(negedge clk);wait_req=1;
      repeat(3)@(negedge clk);wait_req=0;
     end
    end
   join
   if(result!==failcode || sent!==(failcode?0:count))$fatal(1,"completion mismatch size=%0d sent=%0d error=%0d",count,sent,result);
   @(negedge clk);ack=1;request=0;wait_req=0;wait(state==0);
   $display("PASS bridge buffer size=%0d error=%0d bytes=%0d blocks=%0d",count,failcode,sent,blocks-start_blocks);
  end
 endtask
 initial begin
  run_case(0,0);run_case(1,0);run_case(3,0);run_case(4,0);run_case(1024,0);run_case(1027,0);run_case(2049,0);run_case(1027,3);
  // Reset while a byte strobe is active must discard completion and ownership.
  @(negedge clk);size=32;error=0;request=1;
  wait(state==3);fill_block();wait(wr);@(negedge clk);resetn=0;
  @(negedge clk);if(wr || complete || download || state!=0)$fatal(1,"reset did not cancel transfer");
  $display("PASS bridge buffer active reset cancellation");$finish;
 end
endmodule
