#!/usr/bin/env python3
"""Actual exported bridge with the isolated synthesizable transport control."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from prepare_companion_bridge import derive
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--premature-drain-negative',action='store_true');parser.add_argument('--guarded-reader',action='store_true');args=parser.parse_args()
 if args.guarded_reader and args.premature_drain_negative:parser.error('Use separate probes')
 out=ROOT/('build/companion-transport-control-negative' if args.premature_drain_negative else 'build/companion-transport-reader-test' if args.guarded_reader else 'build/companion-transport-control-test');out.mkdir(parents=True,exist_ok=True)
 sources=['src/fpga/core/core_bridge_cmd.v','src/fpga/apf/common.v',
  'tests/tb_companion_transport_chain.sv','tools/prepare_companion_bridge.py',
  'tools/test_companion_transport_control.py','src/fpga/core/companion_transport_control.sv',
  'src/fpga/core/reset_release.sv','src/fpga/core/cdc_mailbox.sv','src/fpga/core/bridge_mailboxes.sv',
  'src/fpga/core/companion_payload_buffer.sv','src/fpga/core/companion_command_broker.sv',
  'src/fpga/core/companion_command_mailbox.sv','src/fpga/core/companion_payload_mailbox.sv']
 original=(ROOT/sources[0]).read_text();derived=out/'companion_core_bridge_cmd.v';derived.write_text(derive(original))
 common=(ROOT/sources[1]).read_text();pieces=[]
 for marker in ('module bram_block_dp #(','module synch_3 #'):
  a=common.index(marker);b=common.index('endmodule',a)+len('endmodule');pieces.append(common[a:b])
 ram=out/'actual-common.v';ram.write_text('\n'.join(pieces)+'\n')
 text=(ROOT/sources[2]).read_text()
 text=text.replace('    core_bridge_cmd dut(','''    wire actual_accept,actual_reset,target_idle;wire [197:0] actual_command;
    companion_core_bridge_cmd dut(.diagnostic_command_accepted(actual_accept),
     .diagnostic_command(actual_command),.diagnostic_bridge_reset_n(actual_reset),.diagnostic_target_idle(target_idle),''')
 text=text.replace('dut.bridge_reset_n','actual_reset')
 a=text.index('    reg offer=0');b=text.index('    function automatic [7:0] value',a)
 text=text[:a]+'''    reg offer=0,legacy_offer=0,legacy_busy=0,host_finished=0;
    reg [197:0] cp=0,lp=0;
    assign {bid,boffset,bhi,bbase,blength,bflags,bparam,bresp}=bpacket;
    wire rvalid,release_received,stale_release;
    wire [31:0] rticket;wire [8:0] rbytes;wire [2:0] rerror;
    reg take=0,release_valid=0;reg [31:0] release_ticket=0;
    wire drain_valid,drain_ready,owned_bridge,payload_complete;
    reg [5:0] word_addr=0;wire [31:0] word_data;
    companion_transport_control #(.BUFFER_BASE(32'h60000000)) transport(
     .supervisor_clk(pico),.supervisor_reset_n(sr),.bridge_clk(clk),.bridge_reset_n(actual_reset),
     .legacy_offer(legacy_offer),.legacy_busy(legacy_busy),.legacy_packet(lp),
     .companion_offer(offer),.companion_packet(cp),.legacy_grant(lg),.companion_grant(cg),.companion_rejected(reject),
     .busy(busy),.accepted(accepted),.accepted_ticket(accepted_ticket),.ticket_exhausted(exhausted),
     .bridge_strobe(bvalid),.bridge_packet(bpacket),.bridge_accepted(actual_accept),.bridge_accepted_packet(actual_command),
     .bridge_target_idle(target_idle),.bridge_done(raw_done),.bridge_error(raw_error),.host_finished(host_finished),
     .bridge_wr(wr),.bridge_addr(address),.bridge_wr_data(data),.cpu_word_addr(word_addr),.cpu_word_data(word_data),
     .result_valid(rvalid),.result_take(take),.result_ticket(rticket),.result_bytes(rbytes),.result_error(rerror),
     .release_valid(release_valid),.release_ticket(release_ticket),.release_received(release_received),.stale_release(stale_release),
     .command_idle(cidle),.drain_ready(drain_ready),.drain_valid(drain_valid),.bridge_owned(owned_bridge),.payload_complete(payload_complete),
     .bridge_ticket(bticket),.bridge_companion(bowner));
    always @(posedge clk)if(actual_accept && actual_command !== {bid,boffset,bhi,bbase,blength,bflags,32'h70000000,response_pointer})
     $fatal(1,"exported accepted descriptor differs");
''' + text[b:]
 text=text.replace('broker.state','transport.broker.state')
 text=text.replace('      cp={','      host_finished=0;cp={')
 # Explicitly withhold host-finished after completion AND release. This catches
 # any wrapper that incorrectly frees storage from local idle/completion alone.
 text=text.replace('      wait(!busy && cidle && drain_ready && !drain_valid);legacy_busy=0;', '''      repeat(12)@(negedge pico);
      if(!busy || !owned_bridge || drain_valid)$fatal(1,"host unfinished freed ownership");
      host_finished=1;
      wait(!busy && cidle && drain_ready && !drain_valid);legacy_busy=0;''')
 if args.guarded_reader:
  sources.append('src/fpga/core/companion_payload_reader.sv')
  text=text.replace('reg [5:0] word_addr=0;wire [31:0] word_data;','''wire [5:0] word_addr;wire [31:0] word_data;
    reg read_request=0,read_consume=0;reg [8:0] read_offset=0;reg [31:0] read_ticket=0;
    wire read_ready,read_valid,read_failed;wire [7:0] read_data;integer guarded_good=0,guarded_bad=0;
    companion_payload_reader reader(pico,sr,accepted,accepted_ticket,rvalid,rticket,rbytes,rerror,take,release_valid,release_ticket,
     read_request,read_ready,read_ticket,read_offset,read_valid,read_consume,read_data,read_failed,word_addr,word_data);
    task guarded_read(input integer at,input [31:0] tag,input bit bad);
     begin wait(read_ready);@(negedge pico);read_offset=at;read_ticket=tag;read_request=1;
      wait(read_valid);@(negedge pico);
      if(read_failed!==bad || read_data!==(bad?8'b0:value(at)))$fatal(1,"composed guarded read failed at=%d tag=%d bad=%b data=%h fail=%b active=%d revoked=%b",at,tag,bad,read_data,read_failed,reader.active_ticket,reader.revoked);
      if(bad)guarded_bad=guarded_bad+1;else guarded_good=guarded_good+1;
      read_consume=1;@(negedge pico);read_consume=0;read_request=0;repeat(2)@(negedge pico);
     end
    endtask''')
  a=text.index('      if(!legacy && !cancel_early && !short_read && !failcode)for')
  b=text.index('      @(negedge pico);take=1;',a)
  text=text[:a]+'''      if(!legacy && !cancel_early && !short_read && !failcode)begin
       for(j=0;j<count;j=j+1)guarded_read(j,expected_ticket,0);
       guarded_read(count,expected_ticket,1);guarded_read(0,expected_ticket-1,1);
      end else guarded_read(0,expected_ticket,1);
'''+text[b:]
 if args.guarded_reader:text=text.replace('$display("PASS actual transport chain:', '$display("PASS guarded composed bytes:%0d/rejects:%0d",guarded_good,guarded_bad);$display("PASS actual transport chain:',1)
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 control_source=sources[5]
 if args.premature_drain_negative:
  control=out/'premature-drain-control.sv';control.write_text((ROOT/control_source).read_text().replace('bridge_target_idle && bridge_done && host_finished','bridge_target_idle && bridge_done',1));control_source=str(control)
 cmd=['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),str(derived),str(ram),str(fixture),control_source,*sources[6:]]
 compile_run=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(compile_run.stdout+compile_run.stderr)
 if compile_run.returncode:raise SystemExit(compile_run.stdout+compile_run.stderr)
 run=subprocess.run(['vvp',str(out/'test.vvp')],cwd=ROOT,capture_output=True,text=True,timeout=60)
 (out/'run.log').write_text(run.stdout+run.stderr)
 if args.premature_drain_negative:
  if not run.returncode or 'host unfinished freed ownership' not in run.stdout:raise SystemExit('Negative failed to detect premature drain: '+run.stdout+run.stderr)
 elif run.returncode or 'PASS actual transport chain' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 evidence={'state':'expected-counterexample' if args.premature_drain_negative else 'passed','result':run.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},
  'generatedSHA256':{p.name:sha(p) for p in (derived,ram,fixture)},
  'guardedReader':args.guarded_reader,
  'readerFailure':{'reason':'Stale release at acceptance edge compared the previous active ticket; fixed comparison uses newly accepted ticket on that edge. Original conservative any-release revocation fixture also retained.', 'SHA256':{n:sha(ROOT/'build/companion-transport-reader-test'/n) for n in ['initial-fixture-at-run.sv','initial-run.log','acceptance-release-race-reader.sv','acceptance-release-race.log']}} if args.guarded_reader else None,
  'negativeControlSHA256':sha(control) if args.premature_drain_negative else None,
  'preservedFailure':{'reason':'Legacy release pulse was lost when host-finished was delayed; corrected branch retains release until explicit drain.', 'SHA256':{n:sha(ROOT/'build/companion-transport-control-test'/n) for n in ['legacy-release-failure-fixture.sv','legacy-release-failure.log','legacy-release-failure-control.sv']}},
  'qualification':'Synthesizable control composition driven by actual diagnostic bridge acceptance/descriptor/reset/local-idle ports and template BRAM. Sixteen commands including withheld host-finished after result/release; local completion cannot reclaim ownership. Emulated host and modeled legacy offers only; host-finished epoch/no-late-write and real legacy disk/ROM exclusion are external contracts, not established device facts. Guarded byte-reader composition only when guardedReader=true; raw RAM remains an internal integration port otherwise. No MMIO/C/clock binding, Quartus packing/physical CDC/timing/reset recovery or Pocket qualification. Synthetic slot/base, unused datatable stub.'}
 (ROOT/('research/companion/catalog-reader/transport-control-negative-results.json' if args.premature_drain_negative else 'research/companion/catalog-reader/transport-reader-results.json' if args.guarded_reader else 'research/companion/catalog-reader/transport-control-results.json')).write_text(json.dumps(evidence,indent=2)+'\n')
 print(run.stdout.strip())
 if not args.premature_drain_negative:print('PASS host-finished withheld after completion/release:16 ownership checks')
if __name__=='__main__':main()
