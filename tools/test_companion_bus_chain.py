#!/usr/bin/env python3
"""Relative diagnostic bus driving actual supervisor/APF transport composition."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 subprocess.run(['python3','tools/test_companion_supervisor_chain.py'],cwd=ROOT,check=True,capture_output=True,text=True)
 base=ROOT/'build/companion-supervisor-chain-test';out=ROOT/'build/companion-bus-chain-test';out.mkdir(parents=True,exist_ok=True)
 text=(base/'fixture-at-run.sv').read_text()
 text=text.replace('reg read_request=0,read_consume=0;reg [8:0] read_offset=0;reg [31:0] read_ticket=0;', 'wire read_request,read_consume;wire [8:0] read_offset;wire [31:0] read_ticket;')
 text=text.replace('    wire clock_configured;wire [31:0] milliseconds;','')
 marker='    companion_supervisor_adapter #'
 text=text.replace(marker,'''    wire clock_configured;wire [31:0] milliseconds;
    reg bus_valid=0;reg [7:0] bus_addr=0;reg [31:0] bus_wdata=0;reg [3:0] bus_strobes=0;
    wire bus_ready,bus_error,bus_submit,bus_cancel,bus_ack;wire [31:0] bus_rdata,bus_ack_ticket;
    wire [15:0] bus_slot;wire [47:0] bus_offset;wire [8:0] bus_bytes;
    reg [31:0] returned;
    companion_diagnostic_bus bus(pico,sr,1'b1,bus_valid,bus_addr,bus_wdata,bus_strobes,bus_ready,bus_rdata,bus_error,
     bus_submit,front_ready,bus_slot,bus_offset,bus_bytes,front_idle,front_flight,front_failed,front_status,
     front_ticket,front_bytes,front_error,bus_cancel,bus_ack,bus_ack_ticket,
     read_request,read_ready,read_ticket,read_offset,read_valid,read_consume,read_data,read_failed,clock_configured,milliseconds);
    task bus_rw(input [7:0] at,input [31:0] data,input bit writing,input bit bad);
     begin @(negedge pico);bus_addr=at;bus_wdata=data;bus_strobes=writing?15:0;bus_valid=1;
      wait(bus_ready);@(negedge pico);returned=bus_rdata;
      if(bus_error!==bad)$fatal(1,"actual chain bus fault at=%h expected=%b got=%b",at,bad,bus_error);
      repeat(2)@(negedge pico);bus_valid=0;@(negedge pico);
     end
    endtask
''' + marker,1)
 text=text.replace('.submit_valid(offer)', '.submit_valid(bus_submit)').replace('.submit_slot(cp[197:182]),.submit_offset({cp[149:134],cp[181:150]}),.submit_bytes(cp[78:70])', '.submit_slot(bus_slot),.submit_offset(bus_offset),.submit_bytes(bus_bytes)')
 text=text.replace('.cancel(front_cancel),.ack_valid(front_ack),.ack_ticket(front_ack_ticket)', '.cancel(bus_cancel),.ack_valid(bus_ack),.ack_ticket(bus_ack_ticket)')
 a=text.index('    task guarded_read');b=text.index('    companion_transport_control #',a)
 text=text[:a]+'''    task guarded_read(input integer at,input [31:0] tag,input bit bad);
     begin bus_rw('h20,tag,1,0);bus_rw('h24,at,1,0);bus_rw('h28,0,0,bad);
      if(returned!==(bad?32'h100:32'(value(at))))$fatal(1,"bus guarded byte data");
      if(bad)guarded_bad=guarded_bad+1;else guarded_good=guarded_good+1;
     end
    endtask
''' + text[b:]
 text=text.replace('      legacy_busy=legacy;legacy_offer=legacy;offer=!legacy;', '''      bus_rw('h10,8,1,0);
      legacy_busy=legacy;legacy_offer=legacy;offer=0;
      if(!legacy)begin
       bus_rw('h00,'h345,1,0);bus_rw('h04,'hfff00001,1,0);bus_rw('h08,'h1234,1,0);bus_rw('h0c,count,1,0);bus_rw('h10,1,1,0);
      end''')
 text=text.replace('       front_ack_ticket=expected_ticket-1;front_ack=1;@(negedge pico);front_ack=0;repeat(3)@(negedge pico);', "       bus_rw('h20,expected_ticket-1,1,0);bus_rw('h10,2,1,1);bus_rw('h10,8,1,0);")
 text=text.replace('if(cancel_early==1)begin front_cancel=1;@(negedge pico);front_cancel=0;', "if(cancel_early==1)begin bus_rw('h10,4,1,0);")
 text=text.replace('        front_ack_ticket=front_ticket;front_ack=1;@(negedge pico);front_ack=0;', "        bus_rw('h20,front_ticket,1,0);bus_rw('h10,2,1,0);")
 text=text.replace('        if(!front_status || front_ticket', "        bus_rw('h18,0,0,0);if(returned!==expected_ticket)$fatal(1,\"bus result ticket\");\n        bus_rw('h1c,0,0,0);if(returned!==((32'(rerror)<<16)|fill))$fatal(1,\"bus result info\");\n        if(!front_status || front_ticket")
 text=text.replace('     run_read(64,0,2,0,0);\n', '')
 text=text.replace('commands!=17 || accepted_ticket!=16','commands!=16 || accepted_ticket!=15').replace('chain:17 broker','chain:16 broker')
 text=text.replace('     if(!clock_configured || milliseconds==0)', "     bus_rw('h30,0,0,0);if(returned!=1)$fatal(1,\"bus ABI\");bus_rw('h2c,0,0,0);if(returned==0)$fatal(1,\"bus clock snapshot\");\n     if(!clock_configured || milliseconds==0)")
 text=text.replace('PASS actual supervisor chain','PASS actual diagnostic bus/APF chain')
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 sources=json.loads((ROOT/'research/companion/catalog-reader/supervisor-chain-results.json').read_text())['sourceSHA256']
 names=list(sources)+['src/fpga/core/companion_diagnostic_bus.sv','tools/test_companion_bus_chain.py','src/companion/diagnostic_transport_registers.h']
 for n in ('companion_core_bridge_cmd.v','actual-common.v'):(out/n).write_bytes((base/n).read_bytes())
 rtl=[n for n in names if n.startswith('src/fpga/core/') and n!='src/fpga/core/core_bridge_cmd.v']
 cmd=['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),str(fixture),str(out/'companion_core_bridge_cmd.v'),str(out/'actual-common.v'),*rtl]
 c=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(c.stdout+c.stderr)
 if c.returncode:raise SystemExit(c.stdout+c.stderr)
 r=subprocess.run(['vvp',str(out/'test.vvp')],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(r.stdout+r.stderr)
 if r.returncode or 'PASS actual diagnostic bus/APF chain' not in r.stdout:raise SystemExit(r.stdout+r.stderr)
 evidence={'state':'passed','result':r.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in names},
  'generatedSHA256':{n:sha(out/n) for n in ['fixture-at-run.sv','companion_core_bridge_cmd.v','actual-common.v']},
  'preservedFailure':{'reason':'First fixture referenced timebase wires before declarations under Icarus; corrected declaration ordering only.', 'SHA256':{n:sha(out/n) for n in ['initial-order-failure-compile.log','initial-order-failure-fixture-at-run.sv']}},
  'qualification':'Diagnostic relative bus drives real frontend/broker/tagged CDC/exported APF FSM/template RAM/status/release/drain/timebase. Bus master tasks, emulated host, modeled legacy and host-finished contract; no actual C/Pico driving this chain, production allocation/ROM firmware/raster, physical CDC/timing/packing or Pocket qualification. Sixteen commands include bus cancel after acceptance; pregrant cancel remains separate supervisor-chain proof.'}
 (ROOT/'research/companion/catalog-reader/bus-chain-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print(r.stdout.strip())
if __name__=='__main__':main()
