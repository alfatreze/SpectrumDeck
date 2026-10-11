`timescale 1ns/1ps
module tb_ioctl_sdram #(parameter integer HIGH_CYCLES=1);
 reg sys=0,pico=0,bridge=0;
 always #(1000.0/112/2) sys=~sys;
 // Related ideal clocks: narrow divider pulse or proposed PLL square wave.
 integer divide=0;
 always @(posedge sys) begin divide=(divide+1)%16;pico<=(divide>=1 && divide<=HIGH_CYCLES);end
 always #(1000.0/74.25/2) bridge=~bridge;
 reg resetn=0,init=1,request=0,done=0,ack=0,bridge_wr=0;
 reg [31:0] size=0,bridge_addr=0,bridge_wr_data=0;
 reg [15:0] slot=16'h100;
 wire wr,complete,download;wire [31:0] pos,length,low;wire [15:0] high;
 wire [2:0] result;wire [4:0] state;wire [7:0] byte_data;
 wire ready;
 ioctl_sdram_under_test loader(.clk(pico),.clk_sys(sys),.clk_74a(bridge),.bridge_wr(bridge_wr),.bridge_addr(bridge_addr),.bridge_wr_data(bridge_wr_data),.ram_ready(ready),.ioctl_id_req(slot),
 .pico_reset_n(resetn),.ioctl_download_req(request),.ioctl_size_req(size),.requested_offset(48'h100000000),.ioctl_wait(1'b0),.pico_ioctl_complete_ack(ack),.o_ack_flag(1'b1),.target_dataslot_ack_s(done),.target_dataslot_done_s(done),.target_dataslot_err_s(3'b0),
 .bridge_wstrb(),.ioctl_wr(wr),.ioctl_complete(complete),.ioctl_download(download),.ioctl_addr(pos),.target_dataslot_length(length),.target_dataslot_slotoffset(low),.target_dataslot_slotoffset_48(high),.ioctl_error(result),.ioctl_state(state),.ioctl_dout(byte_data));
 wire gd,gw,gp,rom;wire [31:0] ga;wire [7:0] gb,gi;wire [15:0] gid;
 ioctl_guest_port tuple(sys,resetn,download,wr,pos,byte_data,8'h0,slot,gd,gw,gp,ga,gb,gi,gid,rom);
 wire [24:0] ra;wire [7:0] data;wire rw,rr;
 ioctl_memory_mux mux(sys,gd,gw,ga,gb,gid,gi,ra,data,rw,rr,rom);
 wire [15:0] dq;wire [12:0] a;wire [1:0] ba;wire cs,ras,cas,we,cke,memclk,ml,mh;wire [7:0] dout;
 sdram ram(.init(init),.clk(sys),.SDRAM_DQ(dq),.SDRAM_A(a),.SDRAM_BA(ba),.SDRAM_nCS(cs),.SDRAM_nRAS(ras),.SDRAM_nCAS(cas),.SDRAM_nWE(we),.SDRAM_CKE(cke),.SDRAM_CLK(memclk),.SDRAM_DQML(ml),.SDRAM_DQMH(mh),.addr(ra),.dout(dout),.din(data),.we(rw),.rd(rr),.ready(ready));
 function automatic [7:0] value(input integer n);value=((n*73)^(n>>3)^8'ha7)&255;endfunction
 reg [12:0] row[0:3];integer writes=0,refreshes=0,total_writes=0;
 reg [24:0] physical_address;
 always @(posedge memclk) begin
  if(!cs) case({ras,cas,we})
   3'b011:row[ba]=a;
   3'b001:refreshes=refreshes+1;
   3'b100:begin
    if($realtime<200000 || init) $fatal(1,"WRITE before memory init completes");
    if({mh,ml}!=2'b01 && {mh,ml}!=2'b10) $fatal(1,"Wrong byte mask");
    physical_address={ba,a[8:0],row[ba],ml};
    if(physical_address!==((slot==16'h200 ? 25'h14c000:25'h400000)+writes))
      $fatal(1,"Physical write address mismatch got=%h index=%0d",physical_address,writes);
    if((ml?dq[15:8]:dq[7:0])!==value(writes)) $fatal(1,"Physical write data mismatch index=%0d",writes);
    writes=writes+1;total_writes=total_writes+1;
   end
   default:begin end
  endcase
 end
 task automatic fill_block;
  integer j,base;reg [31:0] word;
  base=writes;
  for(j=0;j<length;j=j+4) begin
   word={value(base+j),value(base+j+1),value(base+j+2),value(base+j+3)};
   @(negedge bridge);bridge_addr=32'h60000000+j;bridge_wr_data=word;bridge_wr=1;
  end
  @(negedge bridge);bridge_wr=0;
  @(negedge pico);done=1;
  wait(state==5);@(negedge pico);done=0;
 endtask
 task automatic run_case(input integer count,input [15:0] id);
  @(negedge pico);size=count;slot=id;writes=0;request=1;ack=0;
  while(!complete) begin
   @(negedge pico);if(state==3 && !done)fill_block();
  end
  if(writes!=count || result!=0) $fatal(1,"Completion before physical writes drain count=%0d got=%0d",count,writes);
  @(negedge pico);ack=1;request=0;
  wait(state==0);@(negedge pico);ack=0;
  $display("PASS loaded %0d bytes slot=%h",count,id);
 endtask
 initial begin
  repeat(4) @(posedge sys);#1;init=0;resetn=1;
  // Start before the SDRAM's 200us initialization; state6 must wait.
  run_case(2049,16'h100);
  run_case(1537,16'h200);
  run_case(3,16'h100);
  if(refreshes<4 || total_writes!=3589) $fatal(1,"Insufficient coverage");
  $display("PASS IOCTL to SDRAM: %0d physical bytes, %0d refreshes, init wait, tails, ROM/media routes, completion drain",total_writes,refreshes);$finish;
 end
 initial begin #5000000;$fatal(1,"Global timeout");end
endmodule
