#!/usr/bin/env python3
"""Linked C coordinator/callbacks/parser on actual Pico with full APF chain."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from build_firmware import write_hex,check_reset_vector
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--corrupt-payload-negative',action='store_true');p.add_argument('--catalog-mount',action='store_true');p.add_argument('--crc-negative',action='store_true');p.add_argument('--application',action='store_true');args=p.parse_args()
 if args.application and not args.catalog_mount:p.error('Application requires catalog mount')
 if args.crc_negative and not args.catalog_mount:p.error('CRC probe requires catalog mount')
 if args.corrupt_payload_negative and args.catalog_mount:p.error('Use separate probes')
 subprocess.run(['python3','tools/test_companion_bus_chain.py'],cwd=ROOT,capture_output=True,text=True,check=True)
 base=ROOT/'build/companion-bus-chain-test';out=ROOT/('build/companion-c-application-crc-negative' if args.application and args.crc_negative else 'build/companion-c-application-chain-test' if args.application else 'build/companion-c-catalog-crc-negative' if args.crc_negative else 'build/companion-c-catalog-chain-test' if args.catalog_mount else 'build/companion-c-cpu-chain-negative' if args.corrupt_payload_negative else 'build/companion-c-cpu-chain-test');out.mkdir(parents=True,exist_ok=True)
 llvm=Path('/opt/homebrew/opt/llvm/bin');lld=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld'
 c_sources=['tests/firmware_diagnostic_transport_probe.c','tests/diagnostic_probe_runtime.c','src/companion/diagnostic_transport.c','src/companion/catalog_transport.c','src/companion/catalog_reader.c']
 if args.catalog_mount:
  c_sources.append('tests/diagnostic_probe_arithmetic.c')
  from test_catalog_reader import synthetic
  import catalog as decoder
  data=synthetic(1);decoded=decoder.decode_catalog(data);assert decoded['games'][0]['title']=='Café 00000'
  (out/'catalog.bin').write_bytes(data);(out/'catalog.hex').write_text('\n'.join(f'{v:02x}' for v in data)+'\n')
  (out/'catalog_fixture.h').write_text(f'#define CATALOG_FIXTURE_BYTES {len(data)}u\n')
  native=subprocess.run(['clang','-std=c11','-O1','-g','-fno-builtin','-fsanitize=address,undefined','tests/diagnostic_probe_arithmetic.c','tests/diagnostic_arithmetic_probe.c','-o',str(out/'arithmetic-probe')],cwd=ROOT,capture_output=True,text=True);(out/'arithmetic-compile.log').write_text(native.stdout+native.stderr)
  if native.returncode:raise SystemExit(native.stdout+native.stderr)
  native=subprocess.run([str(out/'arithmetic-probe')],capture_output=True,text=True);(out/'arithmetic-run.log').write_text(native.stdout+native.stderr)
  if native.returncode or '10000 uint32' not in native.stdout:raise SystemExit(native.stdout+native.stderr)
  c_sources[0]='tests/firmware_catalog_mount_probe.c'
 if args.application:
  c_sources[0]='tests/firmware_diagnostic_application_probe.c';c_sources.append('src/companion/diagnostic_application.c')
 objects=[]
 for source in ['src/firmware/start.S',*c_sources]:
  obj=out/(Path(source).stem+'.o');objects.append(str(obj))
  subprocess.run([str(llvm/'clang'),'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-mno-relax','-ffreestanding','-fno-builtin','-ffunction-sections','-fdata-sections','-Os','-g','-fstack-usage','-Isrc/companion','-I'+str(out),'-c',source,'-o',str(obj)],cwd=ROOT,check=True)
 subprocess.run([str(lld),'--no-relax','--gc-sections','-T','src/firmware/system.ld',*objects,'-Map='+str(out/'probe.map'),'-o',str(out/'probe.elf')],cwd=ROOT,check=True)
 check_reset_vector(out/'probe.elf',str(llvm/'llvm-nm'))
 symbols=subprocess.check_output([str(llvm/'llvm-nm'),'-n',str(out/'probe.elf')],text=True)
 (out/'symbols.txt').write_text(symbols);table={line.split()[-1]:int(line.split()[0],16) for line in symbols.splitlines() if len(line.split())==3}
 subprocess.run([str(llvm/'llvm-objcopy'),'--output-target=binary',str(out/'probe.elf'),str(out/'probe.bin')],check=True)
 write_hex(out/'probe.bin',out/'probe.hex',capacity=16384)
 text=(base/'fixture-at-run.sv').read_text()
 # Replace bus-master drivers and tasks with the actual CPU memory interface.
 a=text.index('    reg bus_valid=0');b=text.index('    companion_supervisor_adapter #',a)
 block=text[a:b];instance=block[block.index('    companion_diagnostic_bus bus('):block.index('    task bus_rw')]
 instance=instance.replace("pico,sr,1'b1,bus_valid",'pico,sr,cpu_selected,bus_valid')
 declarations='''    wire bus_valid;wire [7:0] bus_addr;wire [31:0] bus_wdata;wire [3:0] bus_strobes;
    wire bus_ready,bus_error,bus_submit,bus_cancel,bus_ack;wire [31:0] bus_rdata,bus_ack_ticket;
    wire [15:0] bus_slot;wire [47:0] bus_offset;wire [8:0] bus_bytes;
    wire [31:0] cpu_address,cpu_data;wire cpu_valid,cpu_trap;wire [3:0] cpu_strobes;
    wire cpu_selected=cpu_address[31:8]==24'h500000;
    assign bus_valid=cpu_valid;assign bus_addr=cpu_address[7:0];assign bus_wdata=cpu_data;assign bus_strobes=cpu_strobes;
    wire [31:0] rom_data,ram_data;
    reg memory_ready=0;
    always @(posedge pico)if(!sr)memory_ready<=0;else memory_ready<=cpu_valid && !memory_ready;
    wire cpu_ready=cpu_selected?bus_ready:memory_ready;
    wire [31:0] cpu_read_data=cpu_address[31:28]==0?rom_data:cpu_address[31:28]==1?ram_data:bus_rdata;
    sprom #(.aw(12),.dw(32),.MEM_INIT_FILE("probe.hex")) rom(pico,~sr,cpu_valid&&cpu_address[31:28]==0,1'b1,cpu_address[13:2],rom_data);
    for(genvar bank=0;bank<4;bank=bank+1)begin:workram
     spram #(.aw(12),.dw(8)) ram(pico,~sr,cpu_valid&&cpu_address[31:28]==1,cpu_strobes[bank],1'b1,cpu_address[13:2],cpu_data[bank*8+:8],ram_data[bank*8+:8]);
     initial for(integer n=0;n<4096;n=n+1)ram.mem[n]=8'ha5;
    end
    picorv32 #(.COMPRESSED_ISA(0),.ENABLE_MUL(0),.ENABLE_DIV(0)) cpu(pico,sr,cpu_trap,
      .mem_valid(cpu_valid),.mem_ready(cpu_ready),.mem_addr(cpu_address),.mem_wdata(cpu_data),.mem_wstrb(cpu_strobes),.mem_rdata(cpu_read_data),.irq(32'b0));
    integer cycles=0,host_commands=0;reg [31:0] min_sp=32'h10004000;
    always @(posedge pico)if(sr)begin
     cycles<=cycles+1;
     if(cpu_trap)$fatal(1,"C CPU trap pc=%h",cpu.reg_pc);
     if(cpu.cpuregs[2]>=32'h10000000 && cpu.cpuregs[2]<min_sp)min_sp<=cpu.cpuregs[2];
     if(cpu_valid && cpu_ready && cpu_address[31:28]==1 && cpu_address>=32'h10004000)$fatal(1,"work RAM overflow");
     if(cpu_valid && cpu_ready && cpu_address==32'h60000000 && |cpu_strobes)begin
      if(cpu_data!=32'h1234abcd)$fatal(1,"C probe failure code=%h",cpu_data);
      if(host_commands!=7 || busy || !front_idle || min_sp<BSS_END)$fatal(1,"C ownership/stack/count gate");
      $display("PASS linked C/Pico/APF:7 commands, callbacks/coordinator/seeded string parser, synchronous ROM/poisoned byte RAM, cycles=%0d stack=%0d",cycles,32'h10004000-min_sp);$finish;
     end
     if(cycles>1500000)$fatal(1,"C CPU cycle timeout pc=%h",cpu.reg_pc);
    end
'''
 declarations=declarations.replace('    integer cycles=',f"    localparam [31:0] BSS_END=32'h{table['_bss_end']:08x};\n    integer cycles=")
 # Named ports throughout to retain actual Pico source API.
 declarations=declarations.replace('cpu(pico,sr,cpu_trap,','cpu(.clk(pico),.resetn(sr),.trap(cpu_trap),')
 text=text[:a]+declarations+instance+text[b:]
 a=text.index('    task guarded_read');b=text.index('    companion_transport_control #',a);text=text[:a]+text[b:]
 a=text.index('    task run_read');text=text[:a]+'''    function automatic [7:0] file_byte(input integer position,input integer offset);
     if(offset==0)file_byte=0;
     else if(offset==64)begin case(position)
      0:file_byte="g";1:file_byte="a";2:file_byte="m";3:file_byte="e";4:file_byte=".";5:file_byte="z";6:file_byte="8";7:file_byte="0";default:file_byte=0;endcase end
     else file_byte=value(position);
    endfunction
    integer host_n,host_offset,host_fill;reg [2:0] host_error;
    initial begin repeat(15)@(negedge clk);reset_exit();end
    initial begin
     wait(sr);
     forever begin
      @(posedge actual_accept);host_finished=0;
      wait(dut.target_0[31:16]===16'h636d);
      if(dut.target_20!==32'h345 || dut.target_28!==32'h60000000 || dut.target_0[15:0]!==16'h0181)$fatal(1,"C APF descriptor");
      host_n=dut.target_2C;host_offset=dut.target_24;
      if(host_n<1 || host_n>256)$fatal(1,"C APF length");
      host_fill=host_offset==256?host_n-4:host_n;host_error=host_offset==384?3:0;
      if(host_offset==512)repeat(10000)@(negedge pico);
      if(host_commands%2==0)host_write(32'hf8001000,32'h62750000);
      for(integer n=0;n<host_fill;n=n+4)host_write(32'h60000000+n,{file_byte(n,host_offset),file_byte(n+1,host_offset),file_byte(n+2,host_offset),file_byte(n+3,host_offset)});
      host_write(32'hf8001000,32'h6f6b0000|host_error);
      repeat(1000)@(negedge pico);host_finished=1;host_commands=host_commands+1;
     end
    end
    initial begin #400000000;$fatal(1,"C APF chain timeout");end
endmodule
'''
 if args.catalog_mount:
  text=text.replace('    integer cycles=0,host_commands=0;', '    reg catalog_phase=0;reg [7:0] catalog_bytes[0:'+str(len(data)-1)+'];initial $readmemh("catalog.hex",catalog_bytes);\n    integer cycles=0,host_commands=0;')
  text=text.replace('     if(cpu_valid && cpu_ready && cpu_address==32\'h60000000', '     if(cpu_valid && cpu_ready && cpu_address==32\'h60000004 && |cpu_strobes)catalog_phase<=cpu_data[0];\n     if(cpu_valid && cpu_ready && cpu_address==32\'h60000000')
  text=text.replace('host_commands!=7 || busy', 'host_commands<9 || busy')
  text=text.replace('PASS linked C/Pico/APF:7 commands, callbacks/coordinator/seeded string parser, synchronous ROM/poisoned byte RAM, cycles=%0d stack=%0d",cycles,', 'PASS linked catalog C/Pico/APF:commands=%0d unseeded mount/CRC/page/release, synchronous ROM/poisoned byte RAM, cycles=%0d stack=%0d",host_commands,cycles,')
  text=text.replace('     if(offset==0)file_byte=0;', '     if(catalog_phase)file_byte=(offset+position<'+str(len(data))+')?catalog_bytes[offset+position]:0;\n     else if(offset==0)file_byte=0;')
  text=text.replace('      host_fill=host_offset==256?host_n-4:host_n;host_error=host_offset==384?3:0;', '      if(catalog_phase)begin host_fill=host_n;host_error=0;end else begin host_fill=host_offset==256?host_n-4:host_n;host_error=host_offset==384?3:0;end')
  if args.crc_negative:text=text.replace('catalog_bytes[offset+position]:0;', '(catalog_bytes[offset+position]^((offset==64 && position==0)?1:0)):0;')
 if args.application:
  text=text.replace('    integer cycles=0,host_commands=0;', '    integer step_start=0,max_step_cycles=0;\n    integer cycles=0,host_commands=0;')
  text=text.replace('     if(cpu_trap)', '     if(cpu_valid && cpu_ready && cpu_address==32\'h60000008 && |cpu_strobes)begin if(cpu_data[0])step_start<=cycles;else if(cycles-step_start>max_step_cycles)max_step_cycles<=cycles-step_start;end\n     if(cpu_trap)')
  text=text.replace('$display("PASS linked catalog C/Pico/APF:', '$display("Application max step cycles=%0d",max_step_cycles);$display("PASS linked catalog C/Pico/APF:',1)
  text=text.replace('if(host_offset==512)repeat(10000)', 'if(host_offset==512 || (catalog_phase && host_commands==4 && host_offset==0))repeat(10000)')
  text=text.replace('unseeded mount/CRC/page/release', 'application cancel/drain/retry/unseeded mount/page')
 if args.corrupt_payload_negative:text=text.replace('else file_byte=value(position);','else file_byte=value(position) ^ ((offset==128 && position==0)?1:0);')
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 for n in ('companion_core_bridge_cmd.v','actual-common.v'):(out/n).write_bytes((base/n).read_bytes())
 names=list(json.loads((ROOT/'research/companion/catalog-reader/bus-chain-results.json').read_text())['sourceSHA256'])
 names+=['src/fpga/core/picovr32/picorv32.v','src/fpga/core/sprom.v','src/fpga/core/spram.v','src/firmware/start.S','src/firmware/system.ld',*c_sources,'src/companion/diagnostic_transport.h','src/companion/catalog_transport.h','src/companion/catalog_reader.h','tools/test_companion_c_cpu_chain.py']
 if args.application:names+=['src/companion/diagnostic_application.h']
 if args.catalog_mount:names+=['tools/test_catalog_reader.py','tools/catalog.py','tests/diagnostic_arithmetic_probe.c']
 names=list(dict.fromkeys(names));rtl=[n for n in names if n.startswith('src/fpga/core/') and n!='src/fpga/core/core_bridge_cmd.v']
 c=subprocess.run(['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),str(fixture),str(out/'companion_core_bridge_cmd.v'),str(out/'actual-common.v'),*rtl],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(c.stdout+c.stderr)
 if c.returncode:raise SystemExit(c.stdout+c.stderr)
 r=subprocess.run(['vvp',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=120);(out/'run.log').write_text(r.stdout+r.stderr)
 if args.corrupt_payload_negative:
  if not r.returncode or 'C probe failure code=bad00005' not in r.stdout:raise SystemExit('C corruption negative missed: '+r.stdout+r.stderr)
 elif args.crc_negative:
  if not r.returncode or ('C probe failure code=bad00019' if args.application else 'C probe failure code=bad00010') not in r.stdout:raise SystemExit('Native CRC negative missed: '+r.stdout+r.stderr)
 elif r.returncode or ('PASS linked catalog C/Pico/APF' if args.catalog_mount else 'PASS linked C/Pico/APF') not in r.stdout:raise SystemExit(r.stdout+r.stderr)
 evidence={'state':'expected-counterexample' if args.corrupt_payload_negative else 'expected-counterexample' if args.crc_negative else 'passed','result':r.stdout.strip(),
  'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{n:sha(out/n) for n in ['probe.elf','probe.bin','probe.hex','probe.map','symbols.txt','fixture-at-run.sv','companion_core_bridge_cmd.v','actual-common.v']},
  'tools':{str(p):{'SHA256':sha(p),'version':subprocess.check_output([str(p),'--version'],text=True).splitlines()[0]} for p in [llvm/'clang',lld,llvm/'llvm-objcopy',llvm/'llvm-nm']},
  'preservedLinkFailure':{'reason':'First freestanding link required memmove for compiler-generated by-value initialization; exact undefined-symbol log retained and overlap-safe probe runtime added. Replay initially resolved ld.lld symlink to generic lld driver; that failed replay log also retained, original tool invocation preserved.', 'SHA256':{n:sha(ROOT/'build/companion-c-cpu-chain-test'/n) for n in ['initial-missing-memmove.log','initial-link-replay.log']}},
  'preservedMultiplyLinkFailure':{'reason':'RV32I catalog extent/index arithmetic requires compiler multiplication helpers; preserved failure, finite probe supplies tested shift/add modulo helpers.', 'SHA256':sha(ROOT/'build/companion-c-catalog-chain-test/initial-missing-multiply.log')} if args.catalog_mount else None,
  'helperGoldens':{'result':(out/'arithmetic-run.log').read_text(),'SHA256':sha(out/'arithmetic-run.log')} if args.catalog_mount else None,
  'catalogFixture':{'bytes':len(data),'SHA256':sha(out/'catalog.bin'),'headerSHA256':sha(out/'catalog_fixture.h'),'independentDecoder':'tools/catalog.py','generatedBy':'tools/test_catalog_reader.py synthetic(1)'} if args.catalog_mount else None,
  'romBytes':(out/'probe.bin').stat().st_size,'symbols':{n:table[n] for n in ['_start','_data_start','_data_end','_bss_start','_bss_end','__stacktop','__stack_limit']},
  'stackFrames':{p.name:p.read_text() for p in out.glob('*.su')},
  'catalogMount':args.catalog_mount,'application':args.application,
  'qualification':('Native bounded application cancel/late drain/retry and unseeded catalog mount/page. ' if args.application else 'Unseeded catalog mount/header/payload CRC/game/release validation plus actual bounded page/UTF8 title/release path read of one generated catalog. ' if args.catalog_mount else '')+'Actual linked RV32I C callbacks/coordinator/string continuation on Pico through synchronous ROM, poisoned byte-banked RAM, diagnostic bus and actual exported APF/tagged CDC/template payload/control/drain. Emulated host and host-finished/legacy-idle contract. '+('Generated finite one-game catalog, not general filesystem/device qualification. ' if args.catalog_mount else 'Seeded immutable catalog metadata/zero header, not full mount/CRC/filesystem. ')+' Synthetic CPU decode/slot/base, ideal clocks, observed SP high-water for this finite program only. No production top/native legacy/reset/physical CDC/packing/timing/raster/Pocket qualification.'}
 (ROOT/('research/companion/catalog-reader/c-cpu-chain-negative-results.json' if args.corrupt_payload_negative else 'research/companion/catalog-reader/c-application-crc-negative-results.json' if args.application and args.crc_negative else 'research/companion/catalog-reader/c-application-chain-results.json' if args.application else 'research/companion/catalog-reader/c-catalog-crc-negative-results.json' if args.crc_negative else 'research/companion/catalog-reader/c-catalog-chain-results.json' if args.catalog_mount else 'research/companion/catalog-reader/c-cpu-chain-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print(r.stdout.strip())
if __name__=='__main__':main()
