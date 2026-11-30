#!/usr/bin/env python3
"""Combine a verified native APF fixture with actual C input/presentation/raster."""
import argparse,hashlib,json,subprocess,re,shutil
from pathlib import Path
from PIL import Image
from font_atlas import decode
from test_companion_diagnostic_display import font_rows,expected_frame
from build_firmware import write_hex,check_reset_vector
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--loop',action='store_true');parser.add_argument('--catalog-titles',action='store_true');parser.add_argument('--catalog-loop',action='store_true');args=parser.parse_args()
 if sum([args.loop,args.catalog_titles,args.catalog_loop])>1:parser.error('Choose one isolated profile')
 if args.catalog_loop:args.loop=True;args.catalog_titles=True
 base=ROOT/'build/companion-c-application-chain-test'
 previous=json.loads((ROOT/'research/companion/catalog-reader/c-application-chain-results.json').read_text())
 for name,value in previous['sourceSHA256'].items():
  if sha(ROOT/name)!=value:raise ValueError('Base source drift: '+name)
 for name,value in previous['generatedSHA256'].items():
  if sha(base/name)!=value:raise ValueError('Base artifact drift: '+name)
 out=ROOT/'build'/('companion-c-catalog-loop-chain-test' if args.catalog_loop else 'companion-c-catalog-display-chain-test' if args.catalog_titles else 'companion-c-loop-display-chain-test' if args.loop else 'companion-c-display-chain-test');out.mkdir(parents=True,exist_ok=True)
 host=subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined',
  '-Isrc/companion','src/companion/diagnostic_presentation.c','tests/diagnostic_presentation_probe.c','-o',str(out/'presentation-host-probe')],cwd=ROOT,capture_output=True,text=True)
 (out/'presentation-host-compile.log').write_text(host.stdout+host.stderr)
 if host.returncode:raise SystemExit(host.stdout+host.stderr)
 host=subprocess.run([str(out/'presentation-host-probe')],cwd=ROOT,capture_output=True,text=True)
 (out/'presentation-host-run.log').write_text(host.stdout+host.stderr)
 if host.returncode or 'PASS presentation C callbacks' not in host.stdout:raise SystemExit(host.stdout+host.stderr)
 c_sources=['tests/firmware_diagnostic_display_probe.c','tests/diagnostic_probe_runtime.c',
  'tests/diagnostic_probe_arithmetic.c','src/companion/diagnostic_transport.c','src/companion/catalog_transport.c',
  'src/companion/catalog_reader.c','src/companion/diagnostic_application.c','src/companion/diagnostic_input.c',
  'src/companion/diagnostic_presentation.c']
 if args.loop:
  c_sources[0]='tests/firmware_diagnostic_loop_probe.c';c_sources.append('src/companion/diagnostic_loop.c')
 if args.catalog_titles:
  c_sources[0]='tests/firmware_diagnostic_catalog_display_probe.c';c_sources.append('src/companion/diagnostic_titles.c')
 if args.catalog_loop:
  c_sources[0]='tests/firmware_diagnostic_catalog_loop_probe.c';c_sources.append('src/companion/diagnostic_catalog_loop.c')
 for name in ['catalog_fixture.h','catalog.hex','catalog.bin','companion_core_bridge_cmd.v','actual-common.v']:
  (out/name).write_bytes((base/name).read_bytes())
 llvm=Path('/opt/homebrew/opt/llvm/bin');lld=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld';objects=[]
 for source in ['src/firmware/start.S',*c_sources]:
  obj=out/(Path(source).stem+'.o');objects.append(str(obj))
  subprocess.run([str(llvm/'clang'),'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-mno-relax',
   '-ffreestanding','-fno-builtin','-ffunction-sections','-fdata-sections','-Os','-g','-fstack-usage',
   '-Isrc/companion','-I'+str(out),'-c',source,'-o',str(obj)],cwd=ROOT,check=True)
 subprocess.run([str(lld),'--no-relax','--gc-sections','-T','src/firmware/system.ld',*objects,'-Map='+str(out/'probe.map'),'-o',str(out/'probe.elf')],cwd=ROOT,check=True)
 check_reset_vector(out/'probe.elf',str(llvm/'llvm-nm'))
 symbols=subprocess.check_output([str(llvm/'llvm-nm'),'-n',str(out/'probe.elf')],text=True)
 table={s.split()[-1]:int(s.split()[0],16) for s in symbols.splitlines() if len(s.split())==3}
 (out/'symbols.txt').write_text(symbols)
 subprocess.run([str(llvm/'llvm-objcopy'),'--output-target=binary',str(out/'probe.elf'),str(out/'probe.bin')],check=True)
 write_hex(out/'probe.bin',out/'probe.hex',capacity=16384)
 atlas=decode((ROOT/'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin').read_bytes())
 if args.catalog_titles:
  from test_companion_catalog_display import full_font,catalog_frame
  font=full_font(atlas)
 else:font=font_rows(atlas)
 (out/'font.hex').write_text(''.join(f'{v:02x}\n' for v in font))
 shutil.copyfile(ROOT/'assets/fonts/spectrumdeck-v1/Tamzen-LICENSE.txt',out/'Tamzen-LICENSE.txt')
 text=(base/'fixture-at-run.sv').read_text()
 def replace(old,new):
  nonlocal text
  if text.count(old)!=1:raise ValueError('Fixture anchor drift: '+old)
  text=text.replace(old,new)
 replace('wire cpu_ready=cpu_selected?bus_ready:memory_ready;', '''wire presentation_selected=cpu_address[31:8]==24'h500001;
    wire presentation_ready,presentation_error,publish,publish_ready,display_configured;
    wire [31:0] presentation_data,sampled_key;wire [95:0] packet_status,visible;
    wire cpu_ready=cpu_selected?bus_ready:presentation_selected?presentation_ready:memory_ready;''')
 replace('==1?ram_data:bus_rdata;', '==1?ram_data:presentation_selected?presentation_data:bus_rdata;')
 text=re.sub(r"BSS_END=32'h[0-9a-f]+;",f"BSS_END=32'h{table['_bss_end']:08x};",text,count=1)
 replace('$finish;\n     end\n     if(cycles>1500000)', 'cpu_finished<=1;\n     end\n     if(cycles>2000000)')
 replace('    integer step_start=0,max_step_cycles=0;', '''
    reg pixel_clk=0;always #41 pixel_clk=~pixel_clk;
    reg [31:0] pad_key=32'h10000000;
    reg cpu_finished=0;
    companion_diagnostic_pad pad(clk,raw_reset,pad_key,pico,sr,sampled_key);
    companion_presentation_bus presentation(pico,sr,presentation_selected,cpu_valid,cpu_address[7:0],cpu_data,cpu_strobes,
      presentation_ready,presentation_data,presentation_error,sampled_key,display_configured,publish_ready,publish,packet_status);
    wire [23:0] video_rgb;wire video_de,video_hs,video_vs,video_skip;
    companion_diagnostic_display #(.PIXEL_HZ(12288000),.FONT_FILE("font.hex")) display(
      .supervisor_clk(pico),.supervisor_reset_n(sr),.pixel_clk(pixel_clk),.pixel_reset_n(raw_reset),
      .publish_valid(publish),.publish_ready(publish_ready),.publish_status(packet_status),.visible_status(visible),
      .configured(display_configured),.video_rgb(video_rgb),.video_de(video_de),.video_hs(video_hs),.video_vs(video_vs),.video_skip(video_skip));
    always @(posedge pico)if(sr && cpu_valid && cpu_ready && cpu_address==32'h60000010 && |cpu_strobes)
      case(cpu_data)1:pad_key<=32'h10000020;2:pad_key<=32'h10000000;3:pad_key<=32'h10000010;default:$fatal(1,"input marker");endcase
    integer step_start=0,max_step_cycles=0;''')
 monitor='''
    integer cancel_pixels=0,ready_pixels=0,captured_state=0,frame_pixels=0;
    integer pixels_file;reg capture=0;reg [95:0] captured_status;
    initial pixels_file=$fopen("pixels.hex","w");
    always @(negedge pixel_clk)begin
      #1;
      if(raw_reset)begin
        if(video_vs)begin
          if(capture && frame_pixels!=76800)$fatal(1,"frame size");
          if(ready_pixels==76800 && cancel_pixels==76800 && cpu_finished)begin
            $fclose(pixels_file);
            if(host_commands!=25 || busy || !front_idle)$fatal(1,"display chain ownership");
            $display("PASS linked C/input/Pico/APF/display: cancel/drain/A-retry/native CRC/page, two complete published frames, commands=%0d cycles=%0d stack=%0d maxstep=%0d",host_commands,cycles,32'h10004000-min_sp,max_step_cycles);$finish;
          end
          capture=(visible[7:0]==6 && cancel_pixels==0)||(visible[7:0]==3 && ready_pixels==0);
          frame_pixels=0;captured_state=visible[7:0];captured_status=visible;
          if(capture && visible!==(captured_state==6?96'h000000000000000000000606:96'h000000010000000000000003))$fatal(1,"C status fields");
        end
        if(capture && visible!==captured_status)$fatal(1,"C status tore within frame");
        if(!video_de && video_rgb!==0)$fatal(1,"C display blank RGB");
        if(capture && video_de)begin
          $fwrite(pixels_file,"%06h\\n",video_rgb);frame_pixels=frame_pixels+1;
          if(captured_state==6)cancel_pixels=cancel_pixels+1;else ready_pixels=ready_pixels+1;
        end
      end
    end
'''
 replace('    function automatic [7:0] file_byte',monitor+'    function automatic [7:0] file_byte')
 if args.catalog_titles:
  replace('wire [95:0] packet_status,visible;', 'wire [95:0] packet_status,visible;wire [1519:0] packet_titles,visible_titles;')
  replace('companion_presentation_bus presentation(', 'companion_catalog_bus presentation(')
  replace('publish_ready,publish,packet_status);','publish_ready,publish,packet_status,packet_titles);')
  replace('companion_diagnostic_display #','companion_catalog_display #')
  replace('.publish_status(packet_status),.visible_status(visible),',
   '.publish_status(packet_status),.publish_titles(packet_titles),.visible_titles(visible_titles),.visible_status(visible),')
 if args.loop:
  replace('     cycles<=cycles+1;', '''     cycles<=cycles+1;
     if(cycles%200000==0)$display("Loop progress cycles=%0d host=%0d visible=%h pc=%h",cycles,host_commands,visible,cpu.reg_pc);''')
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 names=list(previous['sourceSHA256'])+c_sources+['src/companion/diagnostic_presentation.h','src/companion/diagnostic_presentation_registers.h',
  'src/companion/diagnostic_input.h','src/fpga/core/companion_diagnostic_pad.sv','src/fpga/core/companion_presentation_bus.sv',
  'src/fpga/core/companion_diagnostic_display.sv','src/fpga/core/companion_diagnostic_raster.sv',
  'tools/test_companion_c_display_chain.py','tools/test_companion_diagnostic_display.py','tools/font_atlas.py',
  'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin','assets/fonts/spectrumdeck-v1/Tamzen-LICENSE.txt','tests/diagnostic_presentation_probe.c']
 names=list(dict.fromkeys(names));rtl=[n for n in names if n.startswith('src/fpga/core/') and n!='src/fpga/core/core_bridge_cmd.v']
 if args.loop:names.append('src/companion/diagnostic_loop.h')
 if args.catalog_loop:names.append('src/companion/diagnostic_catalog_loop.h')
 if args.catalog_titles:
  names+=['src/fpga/core/companion_catalog_bus.sv','src/fpga/core/companion_catalog_display.sv',
   'src/companion/diagnostic_titles.h','src/companion/diagnostic_catalog_registers.h','tools/test_companion_catalog_display.py']
  rtl+=['src/fpga/core/companion_catalog_bus.sv','src/fpga/core/companion_catalog_display.sv']
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_transport_chain','-o',str(out/'test.vvp'),str(fixture),str(out/'companion_core_bridge_cmd.v'),str(out/'actual-common.v'),*rtl],cwd=ROOT,capture_output=True,text=True)
 (out/'compile.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise SystemExit(run.stdout+run.stderr)
 with (out/'run.log').open('w') as log:
  run=subprocess.run(['vvp','-i','-n',str(out/'test.vvp')],cwd=out,stdout=log,stderr=subprocess.STDOUT,text=True,timeout=180 if args.loop else 120)
 run.stdout=(out/'run.log').read_text();run.stderr=''
 if run.returncode or 'PASS linked C/input/Pico/APF/display' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 pixels=(out/'pixels.hex').read_text().splitlines()
 if len(pixels)!=153600:raise ValueError('Published pixel count')
 for i,state in enumerate([6,3]):
  image=Image.new('RGB',(320,240));image.putdata([tuple(bytes.fromhex(p)) for p in pixels[i*76800:(i+1)*76800]])
  image.save(out/f'frame-{state}.png')
  expected=catalog_frame(atlas,state,6 if state==6 else 0,0,0,0,['Café 00000'] if state==3 else []) if args.catalog_titles else expected_frame(atlas,state,6 if state==6 else 0,0,0)
  if image.tobytes()!=expected.tobytes():expected.save(out/f'expected-{state}.png');raise ValueError('Native font oracle')
 evidence={'state':'passed','result':run.stdout.strip(),'hostPresentationResult':host.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in names},
  'baseEvidenceSHA256':sha(ROOT/'research/companion/catalog-reader/c-application-chain-results.json'),
  'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.elf','.bin','.hex','.map','.sv','.png','.v']},
  'romBytes':(out/'probe.bin').stat().st_size,'globalBytes':table['_bss_end']-table['_data_start'],
  'stackFrames':{p.name:p.read_text() for p in out.glob('*.su')},
  'preservedFailures':{p.name:sha(p) for p in list(out.glob('initial-*'))+list(out.glob('progress-declaration*'))+list(out.glob('unsupported-*'))},
  'preservedFailures':{p.name:sha(p) for p in out.glob('initial-*')},
  'tools':{str(p):sha(p) for p in [llvm/'clang',lld,llvm/'llvm-objcopy',llvm/'llvm-nm',Path(shutil.which('iverilog')),Path(shutil.which('vvp'))]},
  'qualification':'Actual linked C application/input/presentation callbacks and Pico/synchronous ROM/poisoned RAM/APF transport/coherent pad/status/raster/glyph simulation. Finite one-game unseeded catalog; modeled host/receiver words/synthetic decode/slot/base, ideal clocks (#41ns pixel is not exact declared12.288MHz), hostfinished and legacy-idle external contracts. No real APF pad receiver/fulltop/source constraints/physical CDC/timing/packing/Pocket or worstcase frame-budget qualification.'}
 if args.loop:evidence['qualification']='Native bounded loop input/application/presentation step; measured markers cover the whole loop. '+evidence['qualification']
 if args.catalog_titles:evidence['qualification']='Actual unseeded APF catalog title conversion/48word ABI2 staging/fullLatin1 display, complete Café title and cancellation frame oracles. Probe uses bounded fullpage staging, not the nonblocking loop profile. '+evidence['qualification']
 if args.catalog_loop:evidence['qualification']='Native incremental ABI2 title loop: one title word per whole measured step, input/application/transport always serviced. Complete canceled/READY Café frames. '+evidence['qualification'].replace('Probe uses bounded fullpage staging, not the nonblocking loop profile. ','')
 (ROOT/'research/companion/diagnostic-target'/('c-catalog-loop-chain-results.json' if args.catalog_loop else 'c-catalog-display-chain-results.json' if args.catalog_titles else 'c-loop-display-chain-results.json' if args.loop else 'c-display-chain-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()
