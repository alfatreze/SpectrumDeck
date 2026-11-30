#!/usr/bin/env python3
"""New native metadata profile; preserved title-loop proof remains unchanged."""
import hashlib,json,re,shutil,subprocess
from pathlib import Path
from build_firmware import write_hex,check_reset_vector
from prepare_companion_metadata_bridge import metadata_bridge
from PIL import Image
from font_atlas import decode
from test_companion_catalog_display import catalog_frame
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 base=ROOT/'build/companion-c-catalog-loop-chain-test';ep=ROOT/'research/companion/diagnostic-target/c-catalog-loop-chain-results.json';old=json.loads(ep.read_text())
 for n,h in old['sourceSHA256'].items():assert sha(ROOT/n)==h,'Base source drift '+n
 for n,h in old['generatedSHA256'].items():assert sha(base/n)==h,'Base artifact drift '+n
 out=ROOT/'build/companion-metadata-cpu-loop-test';out.mkdir(parents=True,exist_ok=True)
 for n in ['catalog_fixture.h','catalog.hex','catalog.bin','font.hex','actual-common.v']:shutil.copyfile(base/n,out/n)
 sources=['tests/firmware_diagnostic_metadata_loop_probe.c','tests/diagnostic_probe_runtime.c','tests/diagnostic_probe_arithmetic.c']+[f'src/companion/{n}.c' for n in ['diagnostic_transport','catalog_transport','catalog_reader','diagnostic_application','diagnostic_input','diagnostic_presentation','diagnostic_titles','diagnostic_catalog_loop','diagnostic_metadata','diagnostic_metadata_recovery','diagnostic_metadata_catalog_loop']]
 llvm=Path('/opt/homebrew/opt/llvm/bin');lld=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld';objects=[]
 for source in ['src/firmware/start.S',*sources]:
  obj=out/(Path(source).stem+'.o');objects.append(str(obj))
  subprocess.run([str(llvm/'clang'),'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-mno-relax','-ffreestanding','-fno-builtin','-ffunction-sections','-fdata-sections','-Os','-g','-fstack-usage','-Isrc/companion','-I'+str(out),'-c',source,'-o',str(obj)],cwd=ROOT,check=True)
 subprocess.run([str(lld),'--no-relax','--gc-sections','-T','src/firmware/system.ld',*objects,'-Map='+str(out/'probe.map'),'-o',str(out/'probe.elf')],cwd=ROOT,check=True)
 check_reset_vector(out/'probe.elf',str(llvm/'llvm-nm'))
 symbols=subprocess.check_output([str(llvm/'llvm-nm'),'-n',str(out/'probe.elf')],text=True);(out/'symbols.txt').write_text(symbols)
 table={s.split()[-1]:int(s.split()[0],16) for s in symbols.splitlines() if len(s.split())==3}
 subprocess.run([str(llvm/'llvm-objcopy'),'--output-target=binary',str(out/'probe.elf'),str(out/'probe.bin')],check=True);write_hex(out/'probe.bin',out/'probe.hex',capacity=16384)
 text=(base/'fixture-at-run.sv').read_text()
 def replace(a,b):
  nonlocal text
  assert text.count(a)==1,a;text=text.replace(a,b)
 table_model=(ROOT/'tests/tb_companion_metadata.sv').read_text();table_model=table_model[table_model.index('module mf_datatable'):table_model.index('module tb_companion_metadata;')]
 a=text.index('module mf_datatable');b=text.index('module tb_companion_transport_chain;');text=text[:a]+table_model+text[b:]
 replace('    companion_core_bridge_cmd dut(','''    reg cold=0;initial begin repeat(5)@(negedge clk);cold=1;end
    wire metadata_update,metadata_write,allcomplete;wire [15:0] metadata_id;wire [31:0] metadata_size,metadata_q;wire [9:0] metadata_address;
    companion_metadata_bridge_cmd dut(.diagnostic_lifetime_reset_n(cold),.diagnostic_slot_update(metadata_update),
     .diagnostic_slot_id(metadata_id),.diagnostic_slot_size(metadata_size),.diagnostic_table_write(metadata_write),.dataslot_allcomplete(allcomplete),''')
 replace(".datatable_addr(10'b0),.datatable_wren(1'b0),.datatable_data(32'b0));", ".datatable_addr(metadata_address),.datatable_q(metadata_q),.datatable_wren(1'b0),.datatable_data(32'b0));")
 replace('    wire cpu_ready=cpu_selected?bus_ready:presentation_selected?presentation_ready:memory_ready;', '''    wire metadata_selected=cpu_address[31:8]==24'h500002;
    wire metadata_ready,metadata_error;wire [31:0] metadata_data;
    companion_diagnostic_catalog_metadata #(.SLOT_CONFIGURED(1),.CATALOG_SLOT(16'h345)) metadata(
     .bridge_clk(clk),.bridge_reset_n(actual_reset),.allcomplete(allcomplete),.table_write(metadata_write),.slot_update(metadata_update),
     .update_id(metadata_id),.update_size(metadata_size),.table_address(metadata_address),.table_q(metadata_q),
     .cpu_clk(pico),.cpu_reset_n(sr),.bus_selected(metadata_selected),.bus_valid(cpu_valid),.bus_address(cpu_address[7:0]),
     .bus_write_strobes(cpu_strobes),.bus_ready(metadata_ready),.bus_error(metadata_error),.bus_read_data(metadata_data));
    always @(posedge pico)if(sr && metadata_error)$fatal(1,"native metadata bus error");
    wire cpu_ready=cpu_selected?bus_ready:presentation_selected?presentation_ready:metadata_selected?metadata_ready:memory_ready;''')
 replace('presentation_selected?presentation_data:bus_rdata;', 'presentation_selected?presentation_data:metadata_selected?metadata_data:bus_rdata;')
 text=re.sub(r"BSS_END=32'h[0-9a-f]+;",f"BSS_END=32'h{table['_bss_end']:08x};",text,count=1)
 replace('if(cycles>2000000)', 'if(cycles>4000000)');replace('if(host_commands!=25 || busy || !front_idle)', 'if(host_commands!=45 || busy || !front_idle)')
 replace('    integer cycles=0,host_commands=0;reg [31:0] min_sp=32\'h10004000;', '')
 replace('    integer step_start=0,max_step_cycles=0;', '''    integer cycles=0,host_commands=0;reg [31:0] min_sp=32'h10004000;
    reg reload_requested=0;
    always @(posedge pico)if(sr && cpu_valid && cpu_ready && cpu_address==32'h60000014 && |cpu_strobes)reload_requested<=1;
    initial begin
     wait(catalog_phase && host_commands==4);
     host_write(32'hf8002000,32'h345);host_write(32'hf8002004,247);host_write(32'hf8000000,32'h434d008f);
     wait(reload_requested);
     host_write(32'hf8000020,32'h345);host_write(32'hf8000024,247);host_write(32'hf8000000,32'h434d008a);
    end
    integer step_start=0,max_step_cycles=0;''')
 bridge=out/'bridge-at-run.v';bridge.write_text(metadata_bridge((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text()))
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 additions=['src/fpga/diagnostic/companion_catalog_metadata.sv','src/fpga/diagnostic/companion_catalog_metadata_link.sv','src/fpga/diagnostic/companion_diagnostic_catalog_metadata.sv','src/fpga/diagnostic/companion_catalog_metadata_bus.sv']
 rtl=[n for n in old['sourceSHA256'] if n.startswith('src/fpga/core/') and n!='src/fpga/core/core_bridge_cmd.v']+additions
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),str(fixture),str(bridge),str(out/'actual-common.v'),*rtl],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 with (out/'run.log').open('w') as log:run=subprocess.run(['vvp','-i','-n',str(out/'test.vvp')],cwd=out,stdout=log,stderr=subprocess.STDOUT,text=True,timeout=300)
 result=(out/'run.log').read_text();assert not run.returncode and 'PASS linked C/input/Pico/APF/display' in result,result
 pixels=(out/'pixels.hex').read_text().splitlines();assert len(pixels)==153600
 atlas=decode((ROOT/'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin').read_bytes())
 for i,state in enumerate([6,3]):
  actual=Image.new('RGB',(320,240));actual.putdata([tuple(bytes.fromhex(v)) for v in pixels[i*76800:(i+1)*76800]])
  expected=catalog_frame(atlas,state,6 if state==6 else 0,0,0,0,['Café 00000'] if state==3 else []);actual.save(out/f'frame-{state}.png');assert actual.tobytes()==expected.tobytes(),'Pixel oracle'
 names=list(dict.fromkeys(list(old['sourceSHA256'])+sources+additions+['src/companion/diagnostic_metadata.h','src/companion/diagnostic_metadata_recovery.h','src/companion/diagnostic_metadata_catalog_loop.h','tools/prepare_companion_metadata_bridge.py','tools/prepare_companion_lifetime_bridge.py','tools/prepare_companion_bridge.py','tools/test_companion_metadata_cpu_loop.py']))
 evidence={'state':'passed','result':result,'baseEvidenceSHA256':sha(ep),'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.sv','.elf','.bin','.hex','.map','.png','.log']},'romBytes':(out/'probe.bin').stat().st_size,'globalBytes':table['_bss_end']-table['_data_start'],'stackFrames':{p.name:p.read_text() for p in out.glob('*.su')},'qualification':'Linked actual C metadata/recovery/input/title loop on Pico/synchronousROM/poisonedRAM/APF acquisition/registered-table model/coherent metadata bank/transport/display. Cold host table and008F then same-size008A remount. Modeled host/receiver, idealclocks, synthetic50000200 metadata window/slot345. Finite247Bcatalog; no physicaltop/vendorRAM/resetoccupied/CDC/timing/Pocket/worstcasebudget qualification.'}
 (ROOT/'research/companion/diagnostic-target/metadata-cpu-loop-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print(result)
if __name__=='__main__':main()
