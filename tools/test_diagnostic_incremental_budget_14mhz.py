#!/usr/bin/env python3
"""Isolated native full-page/255-byte-title workload; no frozen profile overwrite."""
import hashlib,inspect,json,re,shutil,subprocess,tempfile
from pathlib import Path
from build_firmware import write_hex,check_reset_vector
from test_catalog_reader import synthetic
import test_catalog_reader as generator
import catalog
from PIL import Image
from font_atlas import decode
from test_companion_catalog_display import catalog_frame
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ep=ROOT/'research/companion/diagnostic-target/metadata-cpu-loop-results.json';prior=json.loads(ep.read_text());base=ROOT/'build/companion-metadata-cpu-loop-test'
 allowed={'src/companion/diagnostic_titles.c','src/companion/diagnostic_titles.h','src/companion/diagnostic_catalog_loop.c','src/companion/diagnostic_catalog_loop.h'}
 changed={n for n,h in prior['sourceSHA256'].items() if sha(ROOT/n)!=h};assert changed==allowed,changed
 for n,h in prior['generatedSHA256'].items():assert sha(base/n)==h,n
 out=ROOT/'build/diagnostic-incremental-budget-14mhz';out.mkdir(exist_ok=False)
 gen=inspect.getsource(synthetic);old="intern(f'Café {i:05}')";assert gen.count(old)==1
 gen=gen.replace(old,"intern(f'Café {i:05}'+'é'*122)");namespace=dict(vars(generator));exec(gen,namespace);data=namespace['synthetic'](5)
 decoded=catalog.decode_catalog(data);titles=[g['title'] for g in decoded['games']]
 assert len(titles)==5 and all(len(t.encode())==255 for t in titles)
 (out/'generator-at-run.py').write_text(gen);(out/'catalog.bin').write_bytes(data);(out/'catalog.hex').write_text(''.join(f'{b:02x}\n' for b in data));(out/'catalog_fixture.h').write_text(f'#define CATALOG_FIXTURE_BYTES {len(data)}u\n')
 for n in ['font.hex','actual-common.v','bridge-at-run.v']:shutil.copyfile(base/n,out/n)
 probe=ROOT/'tests/firmware_diagnostic_metadata_loop_probe.c';c=probe.read_text().replace('application.catalog.games!=1','application.catalog.games!=5').replace('application.page.count!=1','application.page.count!=5')
 old=' static const char expected[]="Caf\\xc3\\xa9 00000";';assert c.count(old)==1
 c=c.replace(old,' static const char expected[]="'+''.join(f'\\x{b:02x}' for b in titles[0].encode())+'";')
 c=c.replace('0x60000008u=1;', '0x60000008u=1u|((uint32_t)application.state<<8);').replace('0x60000008u=0;', '0x60000008u=((uint32_t)application.state<<8);')
 generated_c=out/'fullpage-probe.c';generated_c.write_text(c)
 sources=[str(generated_c),'tests/diagnostic_probe_runtime.c','tests/diagnostic_probe_arithmetic.c']+[f'src/companion/{n}.c' for n in ['diagnostic_transport','catalog_transport','catalog_reader','diagnostic_application','diagnostic_input','diagnostic_presentation','diagnostic_titles','diagnostic_catalog_loop','diagnostic_metadata','diagnostic_metadata_recovery','diagnostic_metadata_catalog_loop']]
 llvm=Path('/opt/homebrew/opt/llvm/bin');lld=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld';objects=[]
 with (out/'build.log').open('w') as log:
  for source in ['src/firmware/start.S',*sources]:
   obj=out/(Path(source).stem+'.o');objects.append(str(obj))
   subprocess.run([str(llvm/'clang'),'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-mno-relax','-ffreestanding','-fno-builtin','-ffunction-sections','-fdata-sections','-Os','-g','-fstack-usage','-Isrc/companion','-I'+str(out),'-c',source,'-o',str(obj)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(lld),'--no-relax','--gc-sections','-T','src/firmware/system.ld',*objects,'-Map='+str(out/'probe.map'),'-o',str(out/'probe.elf')],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
 check_reset_vector(out/'probe.elf',str(llvm/'llvm-nm'))
 symbols=subprocess.check_output([str(llvm/'llvm-nm'),'-n',str(out/'probe.elf')],text=True);(out/'symbols.txt').write_text(symbols);table={s.split()[-1]:int(s.split()[0],16) for s in symbols.splitlines() if len(s.split())==3}
 subprocess.run([str(llvm/'llvm-objcopy'),'--output-target=binary',str(out/'probe.elf'),str(out/'probe.bin')],check=True);write_hex(out/'probe.bin',out/'probe.hex',capacity=16384)
 text=(base/'fixture-at-run.sv').read_text()
 assert text.count('always #71 pico=~pico;')==1
 text=text.replace('always #71 pico=~pico;', 'always #35.714 pico=~pico;')
 assert text.count('.CLOCK_HZ(7000000)')==1
 text=text.replace('.CLOCK_HZ(7000000)', '.CLOCK_HZ(14000000)')
 def replace(a,b):
  nonlocal text
  assert text.count(a)==1,a;text=text.replace(a,b)
 replace('catalog_bytes[0:246]',f'catalog_bytes[0:{len(data)-1}]')
 text=text.replace('host_write(32\'hf8002004,247)',f"host_write(32'hf8002004,{len(data)})").replace('host_write(32\'hf8000024,247)',f"host_write(32'hf8000024,{len(data)})")
 replace('offset+position<247',f'offset+position<{len(data)}')
 text=re.sub(r"BSS_END=32'h[0-9a-f]+;",f"BSS_END=32'h{table['_bss_end']:08x};",text,count=1)
 replace('host_commands!=45','host_commands<=45');replace('cycles>4000000','cycles>14000000');replace('#400000000;','#2100000000;')
 replace("96'h000000010000000000000003","96'h000000050000000000000003")
 replace('    integer step_start=0,max_step_cycles=0;', '    integer step_start=0,max_step_cycles=0,max_host_n=0,full_reads=0,step_phase=0,max_phase=0,max_exit=0,step_title_cycles=0,max_title_cycles=0;')
 replace('if(cpu_data[0])step_start<=cycles;else if(cycles-step_start>max_step_cycles)max_step_cycles<=cycles-step_start;', 'if(cpu_data[0])begin step_start<=cycles;step_phase<=cpu_data[15:8];step_title_cycles<=0;end else if(cycles-step_start>max_step_cycles)begin max_step_cycles<=cycles-step_start;max_phase<=step_phase;max_exit<=cpu_data[15:8];max_title_cycles<=step_title_cycles;end\n')
 replace('     if(cpu_trap)', f"     if(cpu.reg_pc>=32'h{table['sd_diagnostic_titles_step']:08x} && cpu.reg_pc<32'h{table['sd_diagnostic_catalog_loop_step']:08x})step_title_cycles<=step_title_cycles+1;\n     if(cpu_trap)")
 replace('host_n=dut.target_2C;host_offset=dut.target_24;', 'host_n=dut.target_2C;host_offset=dut.target_24;if(host_n>max_host_n)max_host_n=host_n;if(catalog_phase && host_n==256)full_reads=full_reads+1;')
 replace('$display("PASS linked C/input/Pico/APF/display:', '$display("FULLPAGE max_host_n=%0d full_reads=%0d max_phase=%0d max_exit=%0d max_title_cycles=%0d",max_host_n,full_reads,max_phase,max_exit,max_title_cycles);if(max_host_n!=256 || full_reads==0)$fatal(1,"full copy not exercised");$display("PASS linked C/input/Pico/APF/display:')
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 rtl=[n for n in prior['sourceSHA256'] if (n.startswith('src/fpga/core/') or n.startswith('src/fpga/diagnostic/')) and n.endswith(('.v','.sv')) and n!='src/fpga/core/core_bridge_cmd.v']
 r=subprocess.run(['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),str(fixture),str(out/'bridge-at-run.v'),str(out/'actual-common.v'),*rtl],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr);assert not r.returncode,r.stderr
 stage=Path(tempfile.mkdtemp(prefix='spectrumdeck-fullpage-compiled-'))
 simulation_sources=[fixture,out/'bridge-at-run.v',out/'actual-common.v',*[ROOT/n for n in rtl]]
 assert len({p.name for p in simulation_sources})==len(simulation_sources)
 for p in simulation_sources:shutil.copyfile(p,stage/p.name)
 for n in ('probe.hex','catalog.hex','font.hex'):shutil.copyfile(out/n,stage/n)
 command=['verilator','--binary','--timing','-j','4','-Wno-fatal','--top-module','tb_companion_transport_chain','--Mdir','obj',*[p.name for p in simulation_sources]]
 (out/'simulation-command.json').write_text(json.dumps({'stage':str(stage),'command':command},indent=2)+'\n')
 with (out/'verilator-build.log').open('w') as log:r=subprocess.run(command,cwd=stage,stdout=log,stderr=subprocess.STDOUT,timeout=180)
 assert not r.returncode,(out/'verilator-build.log').read_text()
 with (out/'run.log').open('w') as log:r=subprocess.run([str(stage/'obj/Vtb_companion_transport_chain')],cwd=stage,stdout=log,stderr=subprocess.STDOUT,timeout=180)
 shutil.copyfile(stage/'pixels.hex',out/'pixels.hex')
 result=(out/'run.log').read_text();assert not r.returncode and 'PASS linked C/input/Pico/APF/display' in result,result
 pixels=(out/'pixels.hex').read_text().splitlines();assert len(pixels)==153600
 atlas=decode((ROOT/'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin').read_bytes())
 for i,state in enumerate([6,3]):
  actual=Image.new('RGB',(320,240));actual.putdata([tuple(bytes.fromhex(v)) for v in pixels[i*76800:(i+1)*76800]])
  expected=catalog_frame(atlas,state,6 if state==6 else 0,0,0,0,titles if state==3 else []);actual.save(out/f'frame-{state}.png');assert actual.tobytes()==expected.tobytes(),'Pixel oracle'
 m=re.search(r'frames, commands=(\d+) cycles=(\d+) stack=(\d+) maxstep=(\d+)',result);assert m
 names=list(dict.fromkeys(list(prior['sourceSHA256'])+['tools/test_diagnostic_incremental_budget_14mhz.py','tools/test_catalog_reader.py','tools/catalog.py']))
 evidence={'state':'passed-incremental-title-fullpage-workload-14mhz-model', 'maximumStepEntryState':int(re.search(r'max_phase=(\d+)',result)[1]), 'maximumStepExitState':int(re.search(r'max_exit=(\d+)',result)[1]), 'titleFunctionResidenceCyclesInMaximumStep':int(re.search(r'max_title_cycles=(\d+)',result)[1]), 'simulator':{'name':'Verilator binary two-state digital simulation','version':subprocess.check_output(['verilator','--version'],text=True).strip(),'executableSHA256':sha(Path(shutil.which('verilator')).resolve())},'catalogBytes':len(data),'titleBytesEach':255,'games':5,'measurements':dict(zip(['commands','cycles','observedStackBytes','maximumWholeStepCycles'],map(int,m.groups()))),'result':result,'romBytes':(out/'probe.bin').stat().st_size,'globalBytes':table['_bss_end']-table['_data_start'],'sourceSHA256':{n:sha(ROOT/n) for n in names},'baseEvidenceSHA256':sha(ep),'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.is_file() and p.suffix!='.vvp'},'limits':'Compiled two-state simulation, not Icarus/four-state equivalence. Finite five-row/255UTF8-byte-title workload with CRC256byte reads, actual loop/input/metadata/APF/Pico/title/display. Modeled host/PAD/syntheticbank/idealclocks, CPU ideal period71.428ns with14MHz timebase parameter; not real PLL synthesis/timing. Not all catalog shapes/host delays/input rates, worstcase proof, frozen-top or physical device timing.'}
 (ROOT/'research/companion/diagnostic-target/incremental-budget-14mhz-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print(result)
if __name__=='__main__':main()
