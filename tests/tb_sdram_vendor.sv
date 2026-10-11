`timescale 1ns/1ps
// Bounded, original verification model for burst-one AS4C32M16MSA at 112MHz.
// Ideal pins; checks command minima and CL3 latest-valid/earliest-invalid data.
module tb_sdram_vendor;
 reg clk=0,init=1,rd=0,we=0;
 reg [24:0] addr=0;
 reg [7:0] din=0;
 wire [7:0] dout;
 wire [15:0] dq;
 wire [12:0] a;
 wire [1:0] ba;
 wire cs,ras,cas,wren,cke,memclk,ready,ml,mh;
 reg model_drive=0;
 reg [15:0] model_data=0;
 assign dq=model_drive ? model_data : 16'hzzzz;
 always #(1000.0/112/2) clk=~clk;
 sdram dut(.init(init),.clk(clk),.SDRAM_DQ(dq),.SDRAM_A(a),.SDRAM_BA(ba),
 .SDRAM_nCS(cs),.SDRAM_nRAS(ras),.SDRAM_nCAS(cas),.SDRAM_nWE(wren),
 .SDRAM_CKE(cke),.SDRAM_CLK(memclk),.SDRAM_DQML(ml),.SDRAM_DQMH(mh),
 .addr(addr),.dout(dout),.din(din),.we(we),.rd(rd),.ready(ready));
 reg [15:0] memory[0:65535]; // four banks, 32 rows, 512 columns
 reg [4:0] row[0:3];
 integer active_edge[0:3], bank_ready[0:3];
 integer edge_no=0,last_refresh=-1000,blocked_until=0,first_precharge=0;
 integer refreshes=0,reads=0,writes=0,modes=0,read_edge=-100;
 reg [15:0] read_word;
 reg [15:0] key;
 always @(posedge memclk) begin
  edge_no=edge_no+1;
  if (!cs && {ras,cas,wren}!=3'b111) begin
   if (edge_no<blocked_until) $fatal(1,"Command before tRFC/tMRD/tRP");
   case ({ras,cas,wren})
    3'b010: begin
     modes=0;
     if (!a[10]) $fatal(1,"Expected all-bank startup precharge");
     if (!first_precharge) begin
      first_precharge=edge_no;
      if ($realtime<200000) $fatal(1,"Power-up pause below 200us");
     end
     for(integer b=0;b<4;b=b+1) bank_ready[b]=edge_no+3;
     blocked_until=edge_no+3;
    end
    3'b001: begin
     for(integer b=0;b<4;b=b+1)
      if(edge_no<bank_ready[b]) $fatal(1,"Refresh before bank closes");
     if(modes>=2 && edge_no-last_refresh>875) $fatal(1,"Refresh interval exceeds 64ms/8192");
     last_refresh=edge_no;refreshes=refreshes+1;blocked_until=edge_no+9;
    end
    3'b000: begin
     modes=modes+1;
     if(ba==0 && (a[6:4]!=3 || a[2:0]!=0 || !a[9])) $fatal(1,"Wrong mode");
     if(ba==2 && a!=0) $fatal(1,"Wrong extended mode");
     blocked_until=edge_no+2;
    end
    3'b011: begin
     if(modes<2 || edge_no<bank_ready[ba]) $fatal(1,"ACTIVE before bank/mode ready");
     if(a[12:5]!=0) $fatal(1,"Fixture address exceeds bounded rows");
     row[ba]=a[4:0];active_edge[ba]=edge_no;
    end
    3'b100,3'b101: begin
     if(edge_no-active_edge[ba]<3) $fatal(1,"tRCD violation");
     if(!a[10] || a[9]) $fatal(1,"Expected auto-precharge and supported column");
     key={ba,row[ba],a[8:0]};
     // Conservatively wait tRAS plus tRP and burst completion/recovery plus tRP.
     bank_ready[ba]=active_edge[ba]+9;
     if(bank_ready[ba]<edge_no+6) bank_ready[ba]=edge_no+6;
     if(!wren) begin
      if(model_drive) $fatal(1,"Read/write bus contention");
      if(!ml) memory[key][7:0]=dq[7:0];
      if(!mh) memory[key][15:8]=dq[15:8];
      writes=writes+1;
     end else begin
      read_word=memory[key];read_edge=edge_no;reads=reads+1;
     end
    end
    default: $fatal(1,"Unexpected SDRAM command");
   endcase
  end
  // CL3: output starts at r+2, valid at latest 5.5ns; hold through r+3+2.5ns.
  if(edge_no==read_edge+2) begin #5.5;model_data=read_word;model_drive=1;end
  if(edge_no==read_edge+3) begin #2.5;model_drive=0;end
 end
 task automatic transaction(input bit writing,input [24:0] address,input [7:0] value);
  integer timeout_edges;
  @(posedge clk);#1;addr=address;din=value;
  if(writing) we=1;else rd=1;
  @(posedge clk);#1;
  if(writing) we=0;else rd=0;
  timeout_edges=0;
  while(!ready) begin
   @(posedge clk);#1;timeout_edges=timeout_edges+1;
   if(timeout_edges>100) $fatal(1,"Request timeout");
  end
  if(!writing && dout!==value) $fatal(1,"Read mismatch address=%h got=%h expected=%h",address,dout,value);
 endtask
 integer before_reads;
 initial begin
  for(integer b=0;b<4;b=b+1) begin active_edge[b]=-100;bank_ready[b]=0;end
  for(integer i=0;i<65536;i=i+1) memory[i]=0;
  repeat(4) @(posedge clk);#1;init=0;
  wait(ready);#1;
  for(integer b=0;b<4;b=b+1) begin
   for(integer r=0;r<4;r=r+1) begin
    transaction(1,(b<<23)|(r<<1),8'h31+b+r);
    transaction(1,(b<<23)|(r<<1)|1,8'ha1+b+r);
    transaction(0,(b<<23)|(r<<1),8'h31+b+r);
    // The relay keeps sampling idle pins; publication must hold the word
    // used by the opposite-byte shortcut, even after the bus goes idle.
    repeat(20) @(posedge clk);
    #1;
    if(dout!==8'h31+b+r) $fatal(1,"Published read changed while idle");
    before_reads=reads;
    transaction(0,(b<<23)|(r<<1)|1,8'ha1+b+r);
    if(reads!=before_reads) $fatal(1,"Same-word shortcut lost");
    transaction(1,(b<<23)|(511<<14)|(r<<1),8'h71+b+r);
    transaction(0,(b<<23)|(511<<14)|(r<<1),8'h71+b+r);
   end
  end
  for(integer i=0;i<128;i=i+1) begin
   transaction(1,((i%4)<<23)|(((i*7)%512)<<14)|((i%32)<<1)|(i%2),8'hb3^i);
   transaction(0,((i%4)<<23)|(((i*7)%512)<<14)|((i%32)<<1)|(i%2),8'hb3^i);
  end
  // Idle refresh and 16-bit counter wrap must not lose refreshes.
  repeat(66000) @(posedge clk);
  transaction(0,0,8'hb3);
  // Assert reset after READ issue, before its delayed data capture.
  @(posedge clk);#1;addr=25'h124002;rd=1;
  wait({ras,cas,wren}==3'b101);
  @(posedge clk);#1;init=1;rd=0;
  repeat(4) @(posedge clk);#1;
  if(ready) $fatal(1,"Reset did not withdraw ready");
  init=0;wait(ready);#1;
  transaction(0,1,8'ha1);
  // Reset again after input capture, while its relay/publication is pending.
  @(posedge clk);#1;addr=25'h124004;rd=1;
  wait({ras,cas,wren}==3'b101);
  repeat(4) @(posedge clk);
  #1;init=1;rd=0;
  repeat(4) @(posedge clk);#1;
  if(ready) $fatal(1,"Pending relay escaped reset");
  init=0;wait(ready);#1;
  transaction(0,0,8'hb3);
  if(refreshes<70 || reads<162 || writes!=176) $fatal(1,"Insufficient model coverage");
  $display("PASS vendor model: %0d reads %0d writes %0d refreshes",reads,writes,refreshes);
  $finish;
 end
 initial begin #2000000;$fatal(1,"Global timeout");end
endmodule
