`timescale 1ns/1ps
module tb_companion_guest_launch;
 reg cpu=0,guest=0;always #35 cpu=~cpu;always #4.464 guest=~guest;
 reg reset_n=0,prepare=0,cancel=0,failed=0,idle=1,ev=0,commit=0;
 reg [31:0] ev_epoch=0,commit_epoch=0;reg [2:0] evidence=0;
 wire [31:0] epoch;wire preparing,permission,rejected,exhausted,guest_reset_n;
 companion_guest_launch_control gate(cpu,reset_n,guest,prepare,cancel,failed,idle,
  ev,ev_epoch,evidence,commit,commit_epoch,epoch,preparing,permission,rejected,exhausted,guest_reset_n);
 integer vectors,samples=0;initial vectors=$fopen("guest-reset-vectors.txt","w");
 always @(negedge guest)if(reset_n)begin
  $fdisplay(vectors,"%0d",guest_reset_n);samples=samples+1;
  if(!permission && guest_reset_n)$fatal(1,"guest released without permission");
 end
 task request_prepare;
  begin @(negedge cpu);prepare=1;@(negedge cpu);prepare=0;end
 endtask
 task qualify(input [31:0] token,input [2:0] bits);
  begin @(negedge cpu);ev_epoch=token;evidence=bits;ev=1;@(negedge cpu);ev=0;end
 endtask
 task request_commit(input [31:0] token,input bit reject_expected);
  begin @(negedge cpu);commit_epoch=token;commit=1;@(negedge cpu);commit=0;
   if(rejected!==reject_expected)$fatal(1,"commit qualification mismatch");end
 endtask
 initial begin
  repeat(4)@(negedge cpu);reset_n=1;repeat(6)@(negedge cpu);
  // APF release alone, absent/malformed catalog, and partial media cannot run CPU.
  if(permission || guest_reset_n)$fatal(1,"APF reset exit released guest");
  request_commit(0,1);request_prepare();
  if(epoch!=1 || !preparing)$fatal(1,"prepare epoch");
  qualify(0,7);request_commit(1,1);
  qualify(1,3);request_commit(1,1);
  qualify(1,7);idle=0;request_commit(1,1);
  if(permission || guest_reset_n)$fatal(1,"occupied transfer released guest");
  idle=1;request_commit(0,1);request_commit(1,0);
  repeat(25)@(negedge cpu);if(!guest_reset_n)$fatal(1,"qualified guest did not release");
  cancel=1;@(negedge cpu);cancel=0;repeat(5)@(negedge cpu);
  if(permission || guest_reset_n)$fatal(1,"cancel did not hold guest");
  request_prepare();qualify(1,7);request_commit(1,1);request_commit(2,1);
  qualify(2,7);failed=1;commit=1;commit_epoch=2;@(negedge cpu);failed=0;commit=0;
  if(permission || preparing)$fatal(1,"failure lost priority over commit");
  request_prepare();qualify(3,7);request_commit(3,0);repeat(25)@(negedge cpu);
  // Guest stop does not reset/change the APF lifetime or token counter.
  cancel=1;@(negedge cpu);cancel=0;repeat(5)@(negedge cpu);
  if(epoch!=3 || guest_reset_n)$fatal(1,"guest stop reset ownership epoch");
  // Only the saturation boundary is seeded, not the acquisition path.
  gate.epoch=32'hffffffff;request_prepare();
  if(!exhausted || preparing || permission || !rejected)$fatal(1,"epoch wrapped");
  if(samples<500)$fatal(1,"too few reset replay samples");
  $fclose(vectors);$display("PASS guest launch interlock: stale/partial/busy rejection, qualified release, cancel/failure priority, reprepare/no stale permission, epoch saturation; vectors=%0d",samples);$finish;
 end
 initial begin #30000;$fatal(1,"guest gate timeout");end
endmodule
