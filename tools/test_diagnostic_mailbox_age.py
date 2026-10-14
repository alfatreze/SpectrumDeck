#!/usr/bin/env python3
"""Measure handshake capture age; proposed routing budget is not a constraint."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--early-capture-negative',action='store_true');p.add_argument('--early-reuse-negative',action='store_true');args=p.parse_args()
 assert not(args.early_capture_negative and args.early_reuse_negative)
 out=ROOT/'build'/('diagnostic-mailbox-reuse-negative' if args.early_reuse_negative else 'diagnostic-mailbox-age-negative' if args.early_capture_negative else 'diagnostic-mailbox-age-test');out.mkdir(parents=True,exist_ok=True)
 source=ROOT/'src/fpga/core/cdc_mailbox.sv';text=source.read_text()
 if args.early_capture_negative:
  assert text.count('if (settle == 2)')==1;text=text.replace('if (settle == 2)','if (settle == 0)')
 if args.early_reuse_negative:
  assert text.count('request_toggle == acknowledge_sync[2]')==1
  text=text.replace('request_toggle == acknowledge_sync[2]','request_toggle == acknowledge_sync[0]')
 (out/'mailbox-at-run.sv').write_text(text)
 fixture=ROOT/'tests/tb_cdc_mailbox.sv';text=fixture.read_text()
 # Observe publication immediately after the RTL capture edge, not from a
 # value change on data (identical payloads still have real capture events).
 observer='''
 real launch_time=0,minimum_periods=1000,last_capture=-1,minimum_hold_margin=1000000;
 integer age_checks=0,hold_checks=0;
 reg previous_valid=0;
 always @(negedge sr)last_capture=-1;
 always @(posedge src_clk)if(sr && valid && source_ready)begin
  if(last_capture>=0)begin
   if(($realtime-last_capture)+0.002 < (2*dst_half+6*src_half))$fatal(1,"source updated before held-through-ack bound");
   if(($realtime-last_capture)-(2*dst_half+6*src_half)<minimum_hold_margin)minimum_hold_margin=($realtime-last_capture)-(2*dst_half+6*src_half);
   hold_checks=hold_checks+1;
  end
  launch_time=$realtime;
 end
 always @(posedge dst_clk)begin
  #0.001;
  if(!dr)previous_valid=0;
  else begin
   if(destination_valid && !previous_valid)begin
    if(($realtime-launch_time)+0.002 < 5.0*(2*dst_half))$fatal(1,"mailbox captured before five destination periods");
    if(($realtime-launch_time)/(2*dst_half)<minimum_periods)minimum_periods=($realtime-launch_time)/(2*dst_half);
    age_checks=age_checks+1;
    last_capture=$realtime;
   end
   previous_valid=destination_valid;
  end
 end
 final $display("CAPTURE_AGE checks=%0d minimum_destination_periods=%0.6f HOLD checks=%0d minimum_margin_ns=%0.6f",age_checks,minimum_periods,hold_checks,minimum_hold_margin);
'''
 assert text.count('endmodule')==1;(out/'fixture-at-run.sv').write_text(text.replace('endmodule',observer+'endmodule'))
 reset=ROOT/'src/fpga/core/reset_release.sv'
 r=subprocess.run(['iverilog','-g2012','-s','tb_cdc_mailbox','-o',str(out/'test.vvp'),str(out/'fixture-at-run.sv'),str(out/'mailbox-at-run.sv'),str(reset)],capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr);assert not r.returncode,r.stderr
 r=subprocess.run(['vvp','-n',str(out/'test.vvp')],capture_output=True,text=True,timeout=20);(out/'run.log').write_text(r.stdout+r.stderr)
 if args.early_reuse_negative:assert r.returncode and 'source updated before held-through-ack bound' in r.stdout,r.stdout
 elif args.early_capture_negative:assert r.returncode and 'mailbox captured before five destination periods' in r.stdout,r.stdout
 else:assert not r.returncode and 'PASS mailbox' in r.stdout and 'CAPTURE_AGE checks=' in r.stdout,r.stdout
 record={'state':'expected-counterexample' if args.early_capture_negative or args.early_reuse_negative else 'passed','result':r.stdout,
 'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [source,reset,fixture,Path(__file__)]},
 'generatedSHA256':{f.name:sha(f) for f in out.iterdir() if f.suffix in ['.sv','.log']},
 'proposedContract':'Capture no earlier than five destination periods after launch; next source assignment no earlier than one destination plus three source periods after capture. Clock-aware STA is not pure routing timing. Requires fastest physical clocks/uncertainty/ordinary destination-consume and synchronizer-stage timing; not adopted SDC.',
 'limits':'Finite 199-bit ideal-clock protocol traces at three ratios with random backpressure, joint resets and stopped destination. Not exhaustive phase/metastability/physical routing/STA/device proof. Reset cancels test mailbox transfers; occupied APF reset remains prohibited.'}
 (ROOT/'research/companion/diagnostic-target'/(out.name+'-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(r.stdout)
if __name__=='__main__':main()
