`timescale 1ns/1ps
module tb_guest_cpu_reset;
 reg clk=0,running=1;always begin #5;if(running)clk=~clk;end
 reg guest_reset_n=0,init_reset=1,arch_reset=0,mmc_reset=0,plus3=0;
 reg [63:0] status=0;reg [15:0] Fn=0;reg [2:0] mod=0;
 wire reset,cpu_ready,snap_reset;
 functional_reset_under_test wiring(clk,guest_reset_n,init_reset,arch_reset,snap_reset,mmc_reset,plus3,status,Fn,mod,reset,cpu_ready);
 reg download=0,wr=0;reg [24:0] addr=0;reg [7:0] data=0;reg [4:0] hw_ack=0;
 wire [211:0] regs;wire regset,hwset,wait_req;wire [4:0] hw;
 snap_loader #(1,2,3,4) loader(.clk_sys(clk),.cpu_reset_ready(cpu_ready),.ioctl_download(download),.ioctl_addr(addr),.ioctl_data(data),.ioctl_wr(wr),.ioctl_wait(wait_req),.snap_sna(1'b0),.ram_ready(1'b1),.REG(regs),.REGSet(regset),.reset(snap_reset),.hwset(hwset),.hw(hw),.hw_ack(hw_ack));
 integer vector_file,trace_count=0;reg tracing=0;
 initial vector_file=$fopen("t80-reset-vectors.txt","w");
 always @(negedge clk)if(tracing)begin
  #1; // Sample after stimulus and asynchronous assertion have settled.
  $fdisplay(vector_file,"%0d %0d %053h",cpu_ready,regset,regs);trace_count=trace_count+1;
 end
 task tick;begin @(posedge clk);#1;end endtask
 task put(input integer position,input [7:0] value);begin
  while(wait_req===1'b1)@(negedge clk);
  @(negedge clk);addr=position;data=value;wr=1;
  @(negedge clk);wr=0;
 end endtask
 task begin_file;begin
  @(negedge clk);download=1;hw_ack=0;
  repeat(4)tick();
  if(regset!==0 || cpu_ready!==0)$fatal(1,"New file did not cancel restore and assert reset");
 end endtask
 task finish_file;begin
  while(wait_req===1'b1)@(negedge clk);
  repeat(8)tick();@(negedge clk);download=0;
  repeat(3)tick();
 end endtask
 integer i,p,edges,restored_edges=0;
 initial begin
  repeat(8)tick();guest_reset_n=1;init_reset=0;
  begin_file();
  for(i=0;i<30;i=i+1)put(i,(i==0)?8'h7b:(i==1)?8'h2c:(i==6)?8'h23:(i==7)?8'h41:(i==8)?8'hfe:(i==9)?8'hca:0);
  for(i=0;i<49152;i=i+1)put(i+30,i);
  tracing=1;status[0]=1;finish_file();
  if(!regset || !snap_reset || !hwset)$fatal(1,"Supported snapshot completion missing");
  repeat(8)tick();hw_ack=hw;
  repeat(10)begin tick();if(!regset || cpu_ready)$fatal(1,"Restore expired under secondary reset");end
  status[0]=0;Fn[10]=1;
  repeat(7)begin tick();if(!regset || cpu_ready)$fatal(1,"Keyboard reset lost restore");end
  @(negedge clk);Fn[10]=0;
  for(edges=1;edges<=3;edges=edges+1)begin tick();if(cpu_ready!==(edges==3) || !regset)$fatal(1,"Qualified release/window wrong");end
  // At least four accepting CPU edges after the final release.
  while(regset)begin tick();restored_edges=restored_edges+1;end
  if(restored_edges!=4)$fatal(1,"Restore window was %0d edges",restored_edges);
  // Exercise every distinct non-snapshot reset producer and stopped-clock release.
  for(p=0;p<9;p=p+1)begin
   @(negedge clk);
   case(p)0:status[0]=1;1:Fn[10]=1;2:begin mod=2;Fn[11]=1;end
    3:begin mod=4;Fn[11]=1;end 4:begin mod=6;Fn[11]=1;end
    5:init_reset=1;6:arch_reset=1;7:mmc_reset=1;8:guest_reset_n=0;endcase
   #1;if(cpu_ready!==0)$fatal(1,"Producer %0d did not assert immediately",p);
   running=0;status=0;Fn=0;mod=0;init_reset=0;arch_reset=0;mmc_reset=0;guest_reset_n=1;
   #31;if(cpu_ready!==0)$fatal(1,"Stopped clock released reset");running=1;
   for(edges=1;edges<=3;edges=edges+1)begin tick();if(cpu_ready!==(edges==3))$fatal(1,"Producer release wrong");end
  end
  // Reassert while the local release pipeline is partially filled.
  for(p=1;p<=2;p=p+1)begin
   @(negedge clk);Fn[10]=1;#1;
   @(negedge clk);Fn[10]=0;repeat(p)tick();
   @(negedge clk);mod=2;Fn[11]=1;#1;if(cpu_ready)$fatal(1,"Reassertion did not clear partial release");
   @(negedge clk);Fn=0;mod=0;
   for(edges=1;edges<=3;edges=edges+1)begin tick();if(cpu_ready!==(edges==3))$fatal(1,"Partial release was reused");end
  end
  @(negedge clk);mod=0;Fn[11]=1;tick();if(!cpu_ready)$fatal(1,"NMI-only Fn11 incorrectly reset CPU");
  @(negedge clk);mod=6;plus3=1;tick();if(!cpu_ready)$fatal(1,"Plus3 shadow-reset exclusion changed");
  @(negedge clk);mod=0;Fn=0;plus3=0;
  // Cancel a supported pending restore with a new unsupported file.
  begin_file();for(i=0;i<30;i=i+1)put(i,(i==6)?8'h23:(i==7)?8'h41:0);finish_file();
  if(!regset)$fatal(1,"Second supported restore missing");
  begin_file();for(i=0;i<30;i=i+1)put(i,0);finish_file();hw_ack=0;repeat(8)tick();
  if(regset)$fatal(1,"Unsupported file resurrected stale restore");
  tracing=0;$fclose(vector_file);
  $display("PASS actual functional reset/loader: full 48K Z80, delayed model ack, overlapping resets, four accepting restore edges, nine stopped-clock producers, partial-release reassertion, mode exclusions, stale restore cancellation; vectors=%0d",trace_count);$finish;
 end
 initial begin #10000000;$fatal(1,"Timeout");end
endmodule
