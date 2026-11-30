#!/usr/bin/env python3
"""Linked C native service + companion parser/input on one real Pico/APF path."""
import argparse,hashlib,json,subprocess,tempfile,shutil
from pathlib import Path
from build_firmware import write_hex,check_reset_vector
from test_catalog_reader import synthetic
import catalog
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--foreign-accept-negative',action='store_true');parser.add_argument('--island',action='store_true');args=parser.parse_args()
    # Verilator's make invocation cannot quote a space-bearing --Mdir path.
    out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-companion-cpu-'))
    shutil.copy2(Path(__file__),out/'runner-at-run.py')
    shutil.copy2(ROOT/'tests/firmware_native_companion_probe.c',out/'firmware-at-run.c')
    subprocess.run(['python3','tools/test_companion_legacy_chain.py'],cwd=ROOT,check=True,capture_output=True,text=True)
    base=ROOT/'build/companion-legacy-chain-test'
    data=synthetic(2);assert catalog.decode_catalog(data)['games'][0]['title']=='Café 00000'
    (out/'catalog.hex').write_text('\n'.join(f'{b:02x}' for b in data)+'\n')
    (out/'catalog_fixture.h').write_text(f'#define CATALOG_FIXTURE_BYTES {len(data)}u\n#define CATALOG_FIXTURE_GAMES 2u\n')
    llvm=Path('/opt/homebrew/opt/llvm/bin');lld=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld'
    c=['tests/firmware_native_companion_probe.c','tests/diagnostic_probe_runtime.c','tests/diagnostic_probe_arithmetic.c',
       'src/companion/native_ioctl_service.c','src/companion/diagnostic_transport.c','src/companion/catalog_transport.c',
       'src/companion/catalog_reader.c','src/companion/diagnostic_application.c','src/companion/diagnostic_input.c']
    objects=[]
    for n in ['src/firmware/start.S',*c]:
        obj=out/(Path(n).stem+'.o');objects.append(str(obj))
        subprocess.run([str(llvm/'clang'),'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-mno-relax','-ffreestanding','-fno-builtin','-ffunction-sections','-fdata-sections','-Os','-g','-fstack-usage','-Isrc/companion','-I'+str(out),'-c',n,'-o',str(obj)],cwd=ROOT,check=True)
    link=subprocess.run([str(lld),'--no-relax','--gc-sections','-T','src/firmware/system.ld',*objects,'-Map='+str(out/'probe.map'),'-o',str(out/'probe.elf')],cwd=ROOT,capture_output=True,text=True)
    (out/'link.log').write_text(link.stdout+link.stderr);link.check_returncode()
    check_reset_vector(out/'probe.elf',str(llvm/'llvm-nm'))
    symbols=subprocess.check_output([str(llvm/'llvm-nm'),'-n',str(out/'probe.elf')],text=True);(out/'symbols.txt').write_text(symbols)
    table={l.split()[-1]:int(l.split()[0],16) for l in symbols.splitlines() if len(l.split())==3}
    subprocess.run([str(llvm/'llvm-objcopy'),'--output-target=binary',str(out/'probe.elf'),str(out/'probe.bin')],check=True)
    write_hex(out/'probe.bin',out/'probe.hex',capacity=16384)
    text=(ROOT/'tests/tb_companion_legacy_chain.sv').read_text().replace('tb_companion_legacy_chain','tb_native_companion_cpu')
    text=text.replace('always #71 cpu=~cpu;','always #35.714 cpu=~cpu;')
    text=text.replace('reg request=0,stall=0,cpu_ack=0;reg [31:0] size=0;reg [47:0] start_offset=0;',
        'wire request,cpu_ack;wire [31:0] size;wire [47:0] start_offset;reg stall=0;wire [31:0] requested_low;wire [15:0] requested_high;assign start_offset={requested_high,requested_low};')
    text=text.replace("reg [15:0] slot=16'h100;",'wire [15:0] slot;wire [7:0] requested_index;')
    text=text.replace("reg co=0,ctake=0,crelease=0;reg [31:0] crelease_ticket=0;",'wire co,ctake,crelease;wire [31:0] crelease_ticket;')
    a=text.index(' wire [197:0] cp=');b=text.index('\n wire lifetime=',a)
    text=text[:a]+''' wire [197:0] cp;wire [5:0] word_addr;wire [31:0] word_data;
 wire native_reserved,native_fault;
''' + text[b:]
    text=text.replace('wire admission_busy=legacy_busy;','wire admission_busy=legacy_busy || native_reserved;')
    text=text.replace('lifetime_at_grant<=lifetime;','lifetime_at_grant<=lifetime || native_reserved;')
    a=text.index(' integer commands=0');b=text.index(' always @(posedge bridge)if(actual_accept)',a)
    text=text[:a]+''' integer commands=0,legacy_commands=0,companion_commands=0,bytes_seen=0,total_bytes=0;
 reg old_wr=0,old_request=0;reg [31:0] phase=0,cancel_marks=0;reg [31:0] pad_word=32'h10000000;
 always @(posedge cpu)if(sr)begin
  old_wr<=loader_wr;old_request<=request;
  if(request && !old_request)bytes_seen=0;
  if(cg && native_reserved)$fatal(1,"companion grant inside native reservation");
  if(front_flight && !frontend.granted_seen && !frontend.reader.revoked)$fatal(1,"foreign legacy acceptance reached companion reader");
  if(loader_wr && !old_wr)begin
   if(io_addr!==bytes_seen || byte_data!==value(bytes_seen))$fatal(1,"native CPU byte scoreboard");
   bytes_seen=bytes_seen+1;total_bytes=total_bytes+1;
  end
 end
''' + text[b:]
    a=text.index(' // Emulated host.');text=text[:a]+'''
 wire [31:0] cpu_address,cpu_data;wire cpu_valid,cpu_trap;wire [3:0] cpu_strobes;
 wire native_selected=cpu_address[31:8]==24'h400000;
 wire owner_selected=cpu_address[31:8]==24'h530000;
 wire companion_selected=cpu_address[31:8]==24'h500000;
 wire native_ready,native_error;wire [31:0] native_data;
 wire loader_idle=state==0 && !download && !complete && !request && !loader.ioctl_old_download_req && !legacy_active;
 wire front_idle,front_ready,front_flight,front_failed,front_status;
 wire [31:0] front_ticket;wire [8:0] front_bytes;wire [2:0] front_error;
 companion_native_ioctl_bus native_bus(cpu,sr,native_selected,owner_selected,cpu_valid,
  cpu_address[7:0],cpu_data,cpu_strobes,native_ready,native_data,native_error,
  loader_idle,download,complete,io_error,busy,front_idle,co,
  native_reserved,native_fault,request,cpu_ack,size,requested_low,requested_high,slot,requested_index);
 wire bus_ready,bus_error,bus_submit,bus_cancel,bus_ack;wire [31:0] bus_data,bus_ack_ticket;
 wire [15:0] bus_slot;wire [47:0] bus_offset;wire [8:0] bus_bytes;
 wire read_request,read_ready,read_valid,read_consume,read_failed;wire [31:0] read_ticket;
 wire [8:0] read_offset;wire [7:0] read_data;wire clock_configured;wire [31:0] milliseconds;
 companion_millisecond_clock #(.CLOCK_HZ(14000000)) timebase(cpu,sr,clock_configured,milliseconds);
 companion_diagnostic_bus companion_bus(cpu,sr,companion_selected,cpu_valid,cpu_address[7:0],cpu_data,cpu_strobes,
  bus_ready,bus_data,bus_error,bus_submit,front_ready,bus_slot,bus_offset,bus_bytes,
  front_idle,front_flight,front_failed,front_status,front_ticket,front_bytes,front_error,
  bus_cancel,bus_ack,bus_ack_ticket,read_request,read_ready,read_ticket,read_offset,
  read_valid,read_consume,read_data,read_failed,clock_configured,milliseconds);
 companion_supervisor_adapter #(.BUFFER_BASE(32'h60000000)) frontend(
  cpu,sr,bus_submit,front_ready,bus_slot,bus_offset,bus_bytes,co,cp,cg,reject,busy,accepted,accepted_ticket,
  front_flight,front_failed,front_idle,rvalid,rticket,rbytes,rerror,front_status,front_ticket,front_bytes,front_error,
  bus_cancel,bus_ack,bus_ack_ticket,ctake,crelease,crelease_ticket,release_received,
  read_request,read_ready,read_ticket,read_offset,read_valid,read_consume,read_data,read_failed,word_addr,word_data);
 wire [31:0] sampled_pad;
 companion_diagnostic_pad pad(bridge,bridge_reset,pad_word,cpu,sr,sampled_pad);
 wire [31:0] rom_data,ram_data;reg memory_ready=0;
 always @(posedge cpu)if(!sr)memory_ready<=0;else memory_ready<=cpu_valid && !memory_ready;
 wire cpu_ready=(native_selected || owner_selected)?native_ready:companion_selected?bus_ready:memory_ready;
 wire [31:0] cpu_read_data=(native_selected || owner_selected)?native_data:companion_selected?bus_data:
  cpu_address[31:28]==0?rom_data:cpu_address[31:28]==1?ram_data:
  cpu_address==32'h60000010 ? sampled_pad:32'(cycles);
 sprom #(.aw(12),.dw(32),.MEM_INIT_FILE("probe.hex")) rom(cpu,~sr,cpu_valid&&cpu_address[31:28]==0,1'b1,cpu_address[13:2],rom_data);
 for(genvar bank=0;bank<4;bank=bank+1)begin:workram
  spram #(.aw(12),.dw(8)) ram(cpu,~sr,cpu_valid&&cpu_address[31:28]==1,cpu_strobes[bank],1'b1,cpu_address[13:2],cpu_data[bank*8+:8],ram_data[bank*8+:8]);
  initial for(integer n=0;n<4096;n=n+1)ram.mem[n]=8'ha5;
 end
 picorv32 #(.COMPRESSED_ISA(0),.ENABLE_MUL(0),.ENABLE_DIV(0)) cpu_engine(
  .clk(cpu),.resetn(sr),.trap(cpu_trap),.mem_valid(cpu_valid),.mem_ready(cpu_ready),
  .mem_addr(cpu_address),.mem_wdata(cpu_data),.mem_wstrb(cpu_strobes),.mem_rdata(cpu_read_data),.irq(32'b0));
 integer cycles=0,step_start=0,max_step=0;reg [31:0] min_sp=32'h10004000;
 always @(posedge cpu)if(sr)begin
  cycles<=cycles+1;
  if(cpu_engine.cpuregs[2]>=32'h10000000 && cpu_engine.cpuregs[2]<min_sp)min_sp<=cpu_engine.cpuregs[2];
  if(cpu_trap)$fatal(1,"native C CPU trap");
  if(cpu_valid && cpu_ready && |cpu_strobes)begin
   if(cpu_address==32'h60000004)begin phase<=cpu_data;if(cpu_data==3)pad_word<=32'h10000000;end
   if(cpu_address==32'h60000014)cancel_marks<=cpu_data;
   if(cpu_address==32'h6000000c)begin
    if(cpu_data==1)step_start<=cycles;
    else if(cycles-step_start>max_step)max_step<=cycles-step_start;
   end
   if(cpu_address==32'h60000000)begin
    if(cpu_data!=32'h1234abcd)$fatal(1,"native C firmware observer=%h",cpu_data);
    if(legacy_commands!=4 || companion_commands<20 || total_bytes!=1094 || native_reserved || native_fault || busy || !front_idle || min_sp<BSS_END || cancel_marks!=1)$fatal(1,"native C final ownership/coverage/stack gate native=%0d companion=%0d bytes=%0d",legacy_commands,companion_commands,total_bytes);
    $display("PASS linked native/companion/Pico/APF: legacy=%0d companion=%0d bytes=%0d cycles=%0d stack=%0d max_step=%0d",legacy_commands,companion_commands,total_bytes,cycles,32'h10004000-min_sp,max_step);$finish;
   end
  end
  if(cycles>8000000)$fatal(1,"native C cycle timeout phase=%0d state=%0d PC=%h",phase,state,cpu_engine.reg_pc);
 end
 reg [7:0] catalog_bytes[0:CATALOG_LAST];initial $readmemh("catalog.hex",catalog_bytes);
 integer host_n,host_base;reg [15:0] host_slot;
 initial begin repeat(15)@(negedge bridge);host_write(32'hf8000000,32'h434d0011);end
 initial begin
  wait(sr);forever begin
   @(posedge actual_accept);host_finished=0;
   wait(dut.target_0[31:16]===16'h636d);
   host_slot=dut.target_20[15:0];host_n=dut.target_2C;
   if(host_slot==16'h345)begin
    if(!bowner || host_n<1 || host_n>256)$fatal(1,"catalog descriptor");
    host_base=dut.target_24;
    for(integer n=0;n<host_n;n=n+4)host_write(32'h60000000+n,
     {catalog_bytes[(host_base+n)%CATALOG_BYTES],catalog_bytes[(host_base+n+1)%CATALOG_BYTES],
      catalog_bytes[(host_base+n+2)%CATALOG_BYTES],catalog_bytes[(host_base+n+3)%CATALOG_BYTES]});
   end else begin
    if(bowner || !native_reserved || host_n<1 || host_n>1024)$fatal(1,"native descriptor/reservation");
    host_base=48'({dut.target_20[31:16],dut.target_24}-start_offset);
    if(host_slot==1 && dut.target_24==32'h100)begin
     pad_word=32'h10000020;wait(cancel_marks==1);
     if(!native_reserved || !busy)$fatal(1,"native cancel freed occupied transport");
    end
    for(integer n=0;n<host_n;n=n+4)host_write(32'h60000000+n,
     {value(host_base+n),value(host_base+n+1),value(host_base+n+2),value(host_base+n+3)});
   end
   host_write(32'hf8001000,32'h6f6b0000);commands=commands+1;
   repeat(40)@(negedge cpu);host_finished=1;
  end
 end
 initial begin #1000000000;$fatal(1,"native CPU chain timeout");end
endmodule
'''
    text=text.replace('BSS_END',f"32'h{table['_bss_end']:08x}").replace('CATALOG_LAST',str(len(data)-1)).replace('CATALOG_BYTES',str(len(data)))
    if args.island:
        a=text.index(' companion_legacy_command_adapter adapter');b=text.index('\n`ifdef EARLY_RELEASE',a);text=text[:a]+text[b:]
        a=text.index(' companion_transport_control #');b=text.index(' task host_write',a);text=text[:a]+text[b:]
        a=text.index(' wire native_selected=');b=text.index(' wire [31:0] rom_data,ram_data;',a)
        text=text[:a]+''' wire integration_selected,integration_ready,integration_error,integration_configured;
 wire [31:0] integration_data,sampled_pad;wire front_idle,guest_run,guest_reset_n,guest_fault;
 wire front_flight=integration.front_flight;
 assign cg=integration.cg;assign accepted_ticket=integration.accepted_ticket;
 assign bowner=integration.bowner;
 companion_native_integration_island #(.NATIVE_WINDOW(24'h400000),.TRANSPORT_WINDOW(24'h500000),
  .OWNER_WINDOW(24'h530000),.GUEST_WINDOW(24'h540000),.BUFFER_BASE(32'h60000000),.CLOCK_HZ(14000000)) integration(
  .cpu_clk(cpu),.reset_n(sr),.bridge_clk(bridge),.bridge_reset_n(bridge_reset),.guest_clk(bridge),
  .cpu_address(cpu_address),.cpu_data(cpu_data),.cpu_strobes(cpu_strobes),.cpu_valid(cpu_valid),
  .selected(integration_selected),.ready(integration_ready),.read_data(integration_data),.error(integration_error),.configured(integration_configured),
  .pad_word(pad_word),.sampled_pad(sampled_pad),
  .loader_idle(state==0 && !download && !complete && !request && !loader.ioctl_old_download_req && !legacy_active),
  .loader_download(download),.loader_complete(complete),.loader_error(io_error),
  .loader_strobe(loader_strobe),.loader_packet(loader_packet),.loader_lifetime(lifetime),
  .loader_received(received),.loader_ack(lack),.loader_done(ldone),.loader_result_error(lerror),
  .native_request(request),.native_ack(cpu_ack),.native_size(size),.native_low(requested_low),
  .native_high(requested_high),.native_slot(slot),.native_index(requested_index),
  .reserved(native_reserved),.legacy_active(legacy_active),.busy(busy),.front_idle(front_idle),.native_fault(native_fault),.guest_fault(guest_fault),
  .guest_run(guest_run),.guest_reset_n(guest_reset_n),.bridge_strobe(bvalid),.bridge_packet(bpacket),
  .actual_accept(actual_accept),.actual_packet(actual_packet),.target_idle(target_idle),.bridge_done(raw_done),.bridge_error(raw_error),
  .host_finished(host_finished),.external_fault(1'b0),.bridge_write(host_wr),.bridge_address(host_addr),.bridge_data(host_data));
''' + text[b:]
        text=text.replace('wire cpu_ready=(native_selected || owner_selected)?native_ready:companion_selected?bus_ready:memory_ready;',
                          'wire cpu_ready=integration_selected?integration_ready:memory_ready;')
        a=text.index(' wire [31:0] cpu_read_data=');b=text.index(' sprom #',a)
        text=text[:a]+''' wire [31:0] cpu_read_data=integration_selected?integration_data:
  cpu_address[31:28]==0?rom_data:cpu_address[31:28]==1?ram_data:
  cpu_address==32'h60000010 ? sampled_pad:32'(cycles);
''' + text[b:]
        text=text.replace('!frontend.granted_seen && !frontend.reader.revoked','!integration.frontend.granted_seen && !integration.frontend.reader.revoked')
        text=text.replace('  if(cpu_trap)', '  if(guest_run || guest_reset_n)$fatal(1,"probe firmware released unvalidated guest");\n  if(cpu_valid && cpu_ready && integration_selected && integration_error)$fatal(1,"native integration bus error");\n  if(cpu_trap)')
    fixture=out/'fixture-at-run.sv';fixture.write_text(text)
    for n in ['loader-at-run.sv','companion_core_bridge_cmd.v','common-at-run.v']:shutil.copy2(base/n,out/n)
    sources=json.loads((ROOT/'research/companion/diagnostic-target/legacy-chain-results.json').read_text())['sourceSHA256']
    rtl=[n for n in sources if n.startswith('src/fpga/core/') and n not in ['src/fpga/core/core_top.sv','src/fpga/core/core_bridge_cmd.v']]
    rtl+=['src/fpga/core/'+n for n in ['companion_native_ioctl_bus.sv','companion_supervisor_adapter.sv','companion_payload_reader.sv','companion_diagnostic_bus.sv','companion_millisecond_clock.sv','companion_diagnostic_pad.sv','picovr32/picorv32.v','sprom.v','spram.v']]
    if args.island:rtl+=['src/fpga/core/'+n for n in ['companion_native_integration_island.sv','companion_guest_launch_control.sv','companion_guest_launch_bus.sv']]
    if args.foreign_accept_negative:
        frontend=ROOT/'src/fpga/core/companion_supervisor_adapter.sv';original=frontend.read_text()
        mutant=out/'foreign-accept-frontend.sv';mutant.write_text(original.replace('wire own_accept=in_flight && granted_seen && accepted;','wire own_accept=accepted;'))
        rtl=[str(mutant) if n==str(frontend.relative_to(ROOT)) else n for n in rtl]
    cmd=['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_native_companion_cpu','--Mdir',str(out/'obj'),str(fixture),*[str(out/n) for n in ['loader-at-run.sv','companion_core_bridge_cmd.v','common-at-run.v']],*rtl]
    compiled=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=180);(out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    compiled.check_returncode()
    run=subprocess.run([str(out/'obj/Vtb_native_companion_cpu')],cwd=out,capture_output=True,text=True,timeout=90)
    (out/'run.log').write_text(run.stdout+run.stderr)
    if args.foreign_accept_negative:assert run.returncode!=0 and 'foreign legacy acceptance reached companion reader' in run.stdout,run.stdout+run.stderr
    else:assert run.returncode==0 and 'PASS linked native/companion/Pico/APF' in run.stdout,run.stdout+run.stderr
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    saved=ROOT/'build'/out.name;shutil.copytree(out,saved,ignore=shutil.ignore_patterns('obj'))
    shutil.copy2(out/'obj/Vtb_native_companion_cpu',saved/'simulation.bin')
    report={'state':'expected-counterexample' if args.foreign_accept_negative else 'passed','build':str(saved),'temporaryBuild':str(out),'output':run.stdout.strip(),'romBytes':(out/'probe.bin').stat().st_size,'symbols':{n:table[n] for n in ['_data_start','_data_end','_bss_start','_bss_end','__stacktop']},
      'sourceSHA256':{n:sha(ROOT/n) for n in dict.fromkeys([*sources,*[n for n in rtl if not str(n).startswith('/')],*c,'src/firmware/start.S','src/firmware/system.ld','tools/test_native_companion_cpu.py'])},
      'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.is_file()},
      'limits':'Linked RV32I C native service/companion parser/input on actual Pico/ROM/poisoned RAM/native binding/loader/broker/tagged CDC/APF and typed-pad crossing. Emulated host/current epoch host-finished; synthetic diagnostic owner/observer allocations, ideal clocks, Verilator defined-binary simulation. No renderer/native PAD pins/full Spectrum guest/physical timing/reset/device integration qualification.'}
    name='native-companion-island' if args.island else 'native-companion-cpu'
    (ROOT/'research/companion/diagnostic-target'/(name+('-negative.json' if args.foreign_accept_negative else '-results.json'))).write_text(json.dumps(report,indent=2)+'\n')
    print(str(out));print(run.stdout)
if __name__=='__main__':main()
