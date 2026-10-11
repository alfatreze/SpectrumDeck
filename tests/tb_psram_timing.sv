`timescale 1ns/1ps
// Original pin-schedule observer, not a capacity/retention memory model.
module tb_psram_timing #(parameter CONTENTION_NEGATIVE=0);
 reg clk=0,bank=0,wr=0,rd=0,wh=0,wl=0;
 reg [21:0] addr=0;
 reg [15:0] din=0;
 wire [15:0] dout,dq;
 wire [21:16] a;
 wire available,busy,memclk,adv,cre,ce0,ce1,oe,we,ub,lb;
 real adv_high=-1000,ce_low=-1000,oe_low=-1000;
 reg model_valid=0,model_drive=0;
 real release_until=-1000;
 // Conservative test window: allow access only 70ns after ADV rises,
 // and 20ns after OE falls. A physical trace/clock-delay model is absent.
 always #0.5 begin
  model_drive=((!ce0 || !ce1) && !oe && $realtime>=oe_low+3) || $realtime<release_until;
  model_valid=(!ce0 || !ce1) && !oe &&
    $realtime>=adv_high+70 && $realtime>=ce_low+70 && $realtime>=oe_low+20;
  if(model_drive && dut.data_out_en) $fatal(1,"PSRAM earliest-drive/release bus contention");
 end
 assign dq=model_drive ? 16'ha55a : 16'hzzzz;
 always #(1000.0/56/2) clk=~clk;
 psram #(.CLOCK_SPEED(56)) dut(.clk(clk),.bank_sel(bank),.addr(addr),
 .write_en(wr),.data_in(din),.write_high_byte(wh),.write_low_byte(wl),
 .read_en(rd),.read_avail(available),.data_out(dout),.busy(busy),
 .cram_a(a),.cram_dq(dq),.cram_wait(1'b1),.cram_clk(memclk),
 .cram_adv_n(adv),.cram_cre(cre),.cram_ce0_n(ce0),.cram_ce1_n(ce1),
 .cram_oe_n(oe),.cram_we_n(we),.cram_ub_n(ub),.cram_lb_n(lb));
 always @(posedge adv) adv_high=$realtime;
 always @(negedge ce0 or negedge ce1) ce_low=$realtime;
 always @(negedge oe) oe_low=$realtime;
 always @(posedge oe or posedge ce0 or posedge ce1) if(model_drive) release_until=$realtime+7;
 always @(posedge available) if(!model_valid) $fatal(1,"PSRAM capture before access-valid window");
 initial if(CONTENTION_NEGATIVE) begin wait(model_drive);#1;force dut.data_out_en=1;end
 integer edge_no=0,cases=0;
 always @(posedge clk) begin
  edge_no=edge_no+1;#1;
  if(!ce0 && !ce1) $fatal(1,"Both PSRAM dies selected");
  if(memclk || cre) $fatal(1,"Unexpected clock or register mode");
  if(model_valid && dut.data_out_en) $fatal(1,"Address/read bus contention");
  $display("PIN %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %04h %0d",edge_no,busy,adv,ce0,ce1,oe,we,ub,lb,dut.data_out_en,dq,available);
 end
 task automatic request(input bit writing,input bit selected,input [1:0] mask);
  @(negedge clk);bank=selected;addr=22'h120123;din=16'h39c7;wh=mask[1];wl=mask[0];wr=writing;rd=!writing;
  @(negedge clk);wr=0;rd=0;
  wait(!busy);#2;
  if(!writing && (!available || dout!==16'ha55a)) $fatal(1,"Timed read capture failed: %h",dout);
  cases=cases+1;
 endtask
 initial begin
  repeat(4) @(negedge clk);
  for(integer b=0;b<2;b=b+1) begin
   for(integer m=0;m<4;m=m+1) begin request(1,b,m);request(0,b,3);end
  end
  repeat(3) @(negedge clk);
  $display("PASS PSRAM schedule %0d requests",cases);$finish;
 end
 initial begin #20000;$fatal(1,"Timeout");end
endmodule
