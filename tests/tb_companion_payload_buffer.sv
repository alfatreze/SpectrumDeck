`timescale 1ns/1ps
module tb_companion_payload_buffer;
 reg clk=0,cpu_clk=0;always #7 clk=~clk;always #19 cpu_clk=~cpu_clk;
 reg reset_n=0,start=0,done=0,release_req=0,drained=0,wr=0;
 reg [8:0] n=0;reg [2:0] err=0;reg [31:0] addr=0,data=0;reg [5:0] cpu_addr=0;
 wire ready,owned,complete,rejected;wire [8:0] received;wire [2:0] result;wire [31:0] cpu_data;
 companion_payload_buffer #(.BUFFER_BASE(32'h60000000)) dut(
 .clk_74a(clk),.reset_n(reset_n),.start(start),.requested_bytes(n),.ready(ready),.owned(owned),.complete(complete),
 .transfer_done(done),.transfer_error(err),.release_request(release_req),.command_drained(drained),
 .bridge_wr(wr),.bridge_addr(addr),.bridge_wr_data(data),.cpu_clk(cpu_clk),.cpu_word_addr(cpu_addr),
 .cpu_word_data(cpu_data),.received_bytes(received),.result_error(result),.rejected_start(rejected));
 function automatic [7:0] byte_value(input integer i);byte_value=(i*73+19)&255;endfunction
 task automatic write_word(input integer j);
 begin @(negedge clk);wr=1;addr=32'h60000000+j;
 data={byte_value(j),byte_value(j+1),byte_value(j+2),byte_value(j+3)};
 @(negedge clk);wr=0;end endtask
 task automatic begin_read(input integer count);
 begin @(negedge clk);n=count;start=1;done=0;err=0;drained=0;release_req=0;
 @(negedge clk);start=0;if(!owned || ready)$fatal(1,"not owned");end endtask
 task automatic finish_read(input integer expected,input integer error_code);
 begin @(negedge clk);done=1;err=error_code;
 repeat(3)@(negedge clk);done=0;
 if(!complete || received!=expected || result!=(error_code?error_code:(expected!=n?7:0)))$fatal(1,"count/error mismatch");
 end endtask
 task automatic drain_read;
 begin @(negedge clk);release_req=1;
 repeat(3)@(negedge clk);if(ready || !owned)$fatal(1,"premature release");
 release_req=0;drained=1;repeat(2)@(negedge clk);drained=0;
 if(!ready || owned)$fatal(1,"not drained");end endtask
 integer count,j,k;
 initial begin
 repeat(3)@(negedge clk);reset_n=1;
 // Invalid zero/oversize requests cannot reserve the buffer.
 @(negedge clk);n=0;start=1;@(negedge clk);start=0;
 if(!rejected || owned)$fatal(1,"zero request accepted");
 @(negedge clk);n=257;start=1;@(negedge clk);start=0;
 if(!rejected || owned)$fatal(1,"oversize request accepted");
 for(count=1;count<=256;count=count+1)begin
  begin_read(count);
  // Duplicate start cannot steal an occupied buffer.
  @(negedge clk);start=1;@(negedge clk);start=0;if(!rejected)$fatal(1,"start not rejected");
  for(j=0;j<count;j=j+4)write_word(j);
  write_word(0); // Duplicate beat must not inflate count.
  finish_read(count,0);
  for(j=0;j<count;j=j+4)begin
   @(negedge cpu_clk);cpu_addr=j/4;repeat(2)@(negedge cpu_clk);
   for(k=0;k<4 && j+k<count;k=k+1)if(cpu_data[k*8+:8]!==byte_value(j+k))$fatal(1,"byte order/read latency");
  end
  // Late bridge writes after completion cannot overwrite published payload.
  @(negedge clk);addr=32'h60000000;data=0;wr=1;@(negedge clk);wr=0;
  @(negedge cpu_clk);cpu_addr=0;repeat(2)@(negedge cpu_clk);
  if(cpu_data[7:0]!==byte_value(0))$fatal(1,"late overwrite");
  drain_read();
 end
 begin_read(8);write_word(0);write_word(0);
 @(negedge clk);wr=1;addr=32'h60000100;data=0;@(negedge clk);wr=0;
 finish_read(4,0);drain_read();
 begin_read(8);write_word(0);write_word(4);finish_read(8,3);drain_read();
 // Final write and done share an edge: settling includes that beat.
 begin_read(4);@(negedge clk);wr=1;addr=32'h60000000;data=32'h13000000;done=1;
 @(negedge clk);wr=0;done=0;repeat(2)@(negedge clk);
 if(!complete || received!=4 || result!=0)$fatal(1,"same-edge done/write");drain_read();
 $display("PASS payload: 256 lengths/duplicate writes/CPU byte order, start ownership, late overwrite, short/error, same-edge completion, acknowledged idle drain");$finish;
 end
 initial begin #10000000;$fatal(1,"timeout");end
endmodule
