#!/usr/bin/env python3
"""Supervisor frontend with real bridge/control/mailboxes/template payload RAM."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--cancel-negative',action='store_true');args=parser.parse_args()
 # Reuse the preserved actual-bridge fixture, keeping the previous proof intact.
 subprocess.run(['python3','tools/test_companion_transport_control.py','--guarded-reader'],cwd=ROOT,check=True,capture_output=True,text=True)
 base=ROOT/'build/companion-transport-reader-test'
 out=ROOT/('build/companion-supervisor-chain-negative' if args.cancel_negative else 'build/companion-supervisor-chain-test');out.mkdir(parents=True,exist_ok=True)
 text=(base/'fixture-at-run.sv').read_text()
 a=text.index('    companion_payload_reader reader(');b=text.index('    task guarded_read',a)
 text=text[:a]+'''    wire front_ready,front_offer,front_flight,front_failed,front_idle,front_status,front_take,front_release;
    wire [197:0] front_packet;wire [31:0] front_ticket,front_release_ticket;wire [8:0] front_bytes;wire [2:0] front_error;
    reg front_cancel=0,front_ack=0;reg [31:0] front_ack_ticket=0;
    companion_supervisor_adapter #(.BUFFER_BASE(32'h60000000)) frontend(
     .clk(pico),.reset_n(sr),.submit_valid(offer),.submit_ready(front_ready),
     .submit_slot(cp[197:182]),.submit_offset({cp[149:134],cp[181:150]}),.submit_bytes(cp[78:70]),
     .offer(front_offer),.packet(front_packet),.grant(cg),.rejected(reject),.transport_busy(busy),
     .accepted(accepted),.accepted_ticket(accepted_ticket),.in_flight(front_flight),.submit_failed(front_failed),.idle(front_idle),
     .result_valid(rvalid),.result_ticket(rticket),.result_bytes(rbytes),.result_error(rerror),
     .status_valid(front_status),.status_ticket(front_ticket),.status_bytes(front_bytes),.status_error(front_error),
     .cancel(front_cancel),.ack_valid(front_ack),.ack_ticket(front_ack_ticket),
     .result_take(front_take),.release_valid(front_release),.release_ticket(front_release_ticket),.release_received(release_received),
     .read_valid(read_request),.read_ready(read_ready),.read_ticket(read_ticket),.read_offset(read_offset),
     .read_response_valid(read_valid),.read_response_take(read_consume),.read_data(read_data),.read_error(read_failed),
     .ram_word_addr(word_addr),.ram_word_data(word_data));
    wire clock_configured;wire [31:0] milliseconds;
    companion_millisecond_clock #(.CLOCK_HZ(7000000)) timebase(pico,sr,clock_configured,milliseconds);
''' + text[b:]
 text=text.replace('reader.active_ticket,reader.revoked','frontend.reader.active_ticket,frontend.reader.revoked')
 text=text.replace('.companion_offer(offer),.companion_packet(cp)', '.companion_offer(front_offer),.companion_packet(front_packet)')
 text=text.replace('.result_take(take)', '.result_take(front_take || take)')
 text=text.replace('.release_valid(release_valid),.release_ticket(release_ticket)', '.release_valid(front_release || release_valid),.release_ticket(release_valid?release_ticket:front_release_ticket)')
 a=text.index('    task run_read(');b=text.index('    initial begin\n     repeat(15)',a)
 text=text[:a]+'''    task run_read(input integer count,input bit legacy,input integer cancel_early,input bit short_read,input [2:0] failcode);
     integer fill;reg [31:0] expected_ticket;
     begin
      wait(front_idle && !busy && cidle && drain_ready && !drain_valid);@(negedge pico);
      host_finished=0;cp={16'h345,32'hfff00001,16'h1234,32'h60000000,32'(count),6'b010000,64'b0};lp=cp;
      expected=cp;expected_ticket=legacy?0:accepted_ticket+1;
      legacy_busy=legacy;legacy_offer=legacy;offer=!legacy;
      @(negedge pico);legacy_offer=0;offer=0;
      if(cancel_early==2)begin front_cancel=1;@(negedge pico);front_cancel=0;end
      wait(dut.target_0[31:16]===16'h636d);wait(accepted);@(negedge pico);
      if(dut.target_20!==32'h12340345 || dut.target_24!==32'hfff00001 || dut.target_2C!==count || bticket!==expected_ticket || bpacket!==expected)$fatal(1,"frontend actual command params");
      if(front_failed || rvalid || payload_complete)$fatal(1,"frontend new epoch stale result");
      if(!legacy && cancel_early!=2)begin
       front_ack_ticket=expected_ticket-1;front_ack=1;@(negedge pico);front_ack=0;repeat(3)@(negedge pico);
       if(front_release || !front_flight)$fatal(1,"frontend stale ack release");
      end
      if(commands==0)begin
       release_ticket=expected_ticket-1;release_valid=1;wait(release_received);
       @(negedge pico);release_valid=0;repeat(3)@(negedge pico);
       if(stale_count!=1 || !owned_bridge || !busy)$fatal(1,"stale release freed frontend transfer");
      end
      if(cancel_early==1)begin front_cancel=1;@(negedge pico);front_cancel=0;repeat(8)@(negedge pico);
       if(front_idle || !busy || !owned_bridge)$fatal(1,"frontend cancel reused transfer");end
      if(commands%2==0)host_write(32'hf8001000,32'h62750000);
      fill=short_read?count-4:count;
      for(j=0;j<fill;j=j+4)host_write(32'h60000000+j,{value(j),value(j+1),value(j+2),value(j+3)});
      host_write(32'hf8001000,32'h6f6b0000|failcode);
      if(cancel_early)begin
       repeat(12)@(negedge pico);if(front_status)$fatal(1,"canceled frontend published result");guarded_read(0,expected_ticket,1);
      end else begin
       wait(rvalid);@(negedge pico);
       if(rticket!==expected_ticket || rbytes!==(legacy?0:fill) || rerror!==(failcode?failcode:short_read?7:0))$fatal(1,"frontend incoherent raw result");
       if(!legacy)begin
        if(!front_status || front_ticket!==expected_ticket || front_bytes!==fill || front_error!==rerror)$fatal(1,"frontend status snapshot");
        if(!short_read && !failcode)begin
         for(j=0;j<count;j=j+1)guarded_read(j,front_ticket,0);
         guarded_read(count,front_ticket,1);guarded_read(0,front_ticket-1,1);
        end else guarded_read(0,front_ticket,1);
        front_ack_ticket=front_ticket;front_ack=1;@(negedge pico);front_ack=0;
       end else begin
        if(front_status || front_flight)$fatal(1,"legacy status leaked to frontend");
        guarded_read(0,expected_ticket,1);
        take=1;@(negedge pico);take=0;release_ticket=0;release_valid=1;wait(release_received);@(negedge pico);release_valid=0;
       end
      end
      repeat(16)@(negedge pico);
      if(!busy || !owned_bridge || drain_valid || front_idle)$fatal(1,"frontend host unfinished freed ownership");
      host_finished=1;wait(!busy && cidle && drain_ready && !drain_valid);legacy_busy=0;
      wait(front_idle);if(front_status || front_flight)$fatal(1,"frontend drain retained ownership");
      commands=commands+1;if(!legacy)companions=companions+1;
     end
    endtask
''' + text[b:]
 text=text.replace('     $display("PASS guarded composed bytes:', '     if(!clock_configured || milliseconds==0)$fatal(1,"frontend clock did not advance");\n     $display("PASS guarded composed bytes:',1)
 text=text.replace('PASS actual transport chain:', 'PASS actual supervisor chain:')
 text=text.replace('if(commands!=16 || accepted_ticket!=15', 'run_read(64,0,2,0,0);\n     if(commands!=17 || accepted_ticket!=16')
 text=text.replace('chain:16 broker','chain:17 broker')
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 sources=['tools/test_companion_supervisor_chain.py','tools/test_companion_transport_control.py',
  'tests/tb_companion_transport_chain.sv','tools/prepare_companion_bridge.py','src/fpga/core/core_bridge_cmd.v','src/fpga/apf/common.v',
  'src/fpga/core/companion_supervisor_adapter.sv','src/fpga/core/companion_millisecond_clock.sv',
  'src/fpga/core/companion_transport_control.sv','src/fpga/core/companion_payload_reader.sv',
  'src/fpga/core/companion_payload_buffer.sv','src/fpga/core/companion_command_broker.sv',
  'src/fpga/core/companion_command_mailbox.sv','src/fpga/core/companion_payload_mailbox.sv',
  'src/fpga/core/reset_release.sv','src/fpga/core/cdc_mailbox.sv','src/fpga/core/bridge_mailboxes.sv']
 for n in ('companion_core_bridge_cmd.v','actual-common.v'):(out/n).write_bytes((base/n).read_bytes())
 frontend_source=sources[6]
 if args.cancel_negative:
  frontend=out/'cancel-negative-frontend.sv';frontend.write_text((ROOT/frontend_source).read_text().replace('(cancel || (ack_valid', '(1\'b0 || (ack_valid',1));frontend_source=str(frontend)
 cmd=['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),str(fixture),str(out/'companion_core_bridge_cmd.v'),str(out/'actual-common.v'),frontend_source,*sources[7:]]
 compiled=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(compiled.stdout+compiled.stderr)
 if compiled.returncode:raise SystemExit(compiled.stdout+compiled.stderr)
 run=subprocess.run(['vvp',str(out/'test.vvp')],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.cancel_negative:
  if not run.returncode or 'canceled frontend published result' not in run.stdout:raise SystemExit('Cancel negative missed: '+run.stdout+run.stderr)
 elif run.returncode or 'PASS actual supervisor chain' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 evidence={'state':'expected-counterexample' if args.cancel_negative else 'passed','result':run.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},
  'generatedSHA256':{n:sha(out/n) for n in ['fixture-at-run.sv','companion_core_bridge_cmd.v','actual-common.v']},
  'preservedFailure':{'reason':'Initial preaccept-cancel fixture applied a stale-ack no-release assertion after intentional cancellation already requested release; observer now excludes that canceled branch, RTL unchanged.', 'SHA256':{n:sha(ROOT/'build/companion-supervisor-chain-test'/n) for n in ['preaccept-observer-failure-run.log','preaccept-observer-failure-fixture-at-run.sv','preaccept-observer-failure-tool.py']}},
  'negativeFrontendSHA256':sha(frontend) if args.cancel_negative else None,
  'qualification':'Actual exported APF command FSM/broker/tagged CDC/template BRAM/control/result/release/drain with supervisor frontend and guarded byte copy. Emulated host, modeled legacy offer/busy and host-finished contract, unused datatable stub.7MHz timebase parameter observed only as cycle-based count under ideal142ns supervisor clock; not measured physical frequency. No Pico/MMIO/Ccallbacks/firmware/raster, full native IOCTL/DSK/ROM exclusion, arbitrary late-host/reset, Quartus packing/physical CDC/timing or Pocket qualification. Synthetic slot/base.'}
 (ROOT/('research/companion/catalog-reader/supervisor-chain-negative-results.json' if args.cancel_negative else 'research/companion/catalog-reader/supervisor-chain-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
