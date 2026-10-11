#!/usr/bin/env python3
"""Test production MMIO wiring against the immutable predecessor address map."""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess,os,tempfile
from build_firmware import tool,write_hex,check_reset_vector
ROOT=Path(__file__).resolve().parents[1]

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--native-only',action='store_true');parser.add_argument('--verilator',action='store_true');parser.add_argument('--clock-delay',type=int);parser.add_argument('--skip-native',action='store_true');parser.add_argument('--clock-high-cycles',type=int,choices=[1,8],default=1);args=parser.parse_args()
 if args.clock_delay is not None and not 0<=args.clock_delay<10:parser.error('Clock delay must be 0..9 ns within the fixture parent period')
 if args.native_only and args.skip_native:parser.error('Native-only and skip-native are mutually exclusive')
 out=ROOT/'build/mmio-response-test';out.mkdir(exist_ok=True)
 core=(ROOT/'src/fpga/core/core_top.sv').read_text()
 start=core.index('// MMIO words are banked');end=core.index('\n/*\nalways_comb',start)
 wiring=core[start:end]
 declarations='''
wire [15:0] cont1_key_s=fields[0*32+:16];
wire [63:0] status={fields[2*32+:32],fields[1*32+:32]};
wire status_set=fields[3*32];
wire speed_set=fields[3*32+1];wire [2:0] speed_req=fields[3*32+2+:3];
wire arch_set=fields[3*32+5];wire [4:0] arch=fields[3*32+6+:5];
wire snap_hwset=fields[3*32+11];wire [4:0] snap_hw=fields[3*32+12+:5];
wire [15:0] pico_dataslot_size_u=fields[4*32+:16];
wire [31:0] pico_dataslot_size_l=fields[5*32+:32];
wire [15:0] pico_dataslot_id=fields[6*32+:16];
wire ioctl_download=fields[7*32],pico_dataslot_update=fields[8*32],ioctl_complete=fields[9*32];
wire [2:0] ioctl_error=fields[10*32+:3];
wire [31:0] sd_lba[0:1];assign sd_lba[0]=fields[11*32+:32];assign sd_lba[1]=fields[14*32+:32];
wire [1:0] sd_sector_request=fields[12*32+:2];
wire [31:0] filename_dout=fields[15*32+:32];
wire [7:0] sd_buff_din_plus3=fields[16*32+:8],sd_buff_din_wd=fields[17*32+:8];
wire [31:0] pico_rom_dout=0,pico_workram_dout=0,osd_response_data=0;wire [7:0] osd_ram_dout=0;
'''
 header='''module mmio_wiring(input clk_sys,clk_pico,pico_reset_n,pico_mem_valid,pico_mem_ready,
 input [31:0] pico_address,input [3:0] pico_mem_wstrb,input [575:0] fields,
 output reg [31:0] pico_mem_rd,output ready,
 output [31:0] sample_address,output sampling);
'''
 footer='''assign ready=mmio_response_ready;
assign sample_address=mmio_response.selected_address;
assign sampling=mmio_response.selecting;
endmodule
'''
 (out/'mmio-wiring.sv').write_text(header+declarations+wiring+footer)
 ref=(ROOT/'tests/reference/supervisor_mmio_mux_original.svh').read_text()
 (out/'mmio-reference.sv').write_text('module mmio_reference(input [31:0] pico_address,input [575:0] fields,output reg [31:0] pico_mem_rd);\n'+declarations+ref+'\nendmodule\n')
 # Use the actual ready block, not a replacement approximation.
 start=core.index('  always @(posedge clk_pico) begin');end=core.index('\n  picorv32 #(',start)
 (out/'ready-under-test.svh').write_text(core[start:end])
 # Extract the actual ROM clock selection so the CPU fixture cannot silently
 # keep testing the predecessor after a production clock change.
 import re
 rom=re.search(r'\) pico_rom \(\s*(?://[^\n]*\n\s*)?\.clk\s*\((clk_sys|clk_pico)\)',core)
 if not rom:raise SystemExit('Cannot identify production supervisor ROM clock')
 (out/'rom-clock-under-test.svh').write_text('`define SUPERVISOR_ROM_CLOCK '+rom.group(1)+'\n')
 llvm=Path('/opt/homebrew/opt/llvm/bin')
 clang=tool('SPECTRUMDECK_CLANG','clang',[llvm/'clang'])
 if not os.environ.get('SPECTRUMDECK_CLANG') and (llvm/'clang').is_file():clang=str((llvm/'clang').resolve())
 lld=tool('SPECTRUMDECK_LLD','ld.lld',[ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld'])
 objcopy=tool('SPECTRUMDECK_OBJCOPY','llvm-objcopy',[llvm/'llvm-objcopy']);nm=tool('SPECTRUMDECK_NM','llvm-nm',[llvm/'llvm-nm'])
 subprocess.run([clang,'--target=riscv32','-march=rv32imc','-mno-relax','-c',str(ROOT/'tests/firmware_mmio_probe.S'),'-o',str(out/'probe.o')],check=True)
 subprocess.run([lld,'--no-relax','-T',str(ROOT/'src/firmware/system.ld'),str(out/'probe.o'),'-o',str(out/'probe.elf')],check=True)
 check_reset_vector(out/'probe.elf',nm)
 subprocess.run([objcopy,'--output-target=binary',str(out/'probe.elf'),str(out/'probe.bin')],check=True)
 write_hex(out/'probe.bin',out/'probe.hex');shutil.copy2(ROOT/'src/firmware/firmware.hex',out/'firmware.hex')
 sources=[ROOT/'src/fpga/core/reset_release.sv',ROOT/'src/fpga/core/supervisor_mmio.sv',out/'mmio-wiring.sv',out/'mmio-reference.sv']
 results=[]
 cases=[('tb_supervisor_mmio_cpu',['-Ptb_supervisor_mmio_cpu.REAL_FIRMWARE=1'])] if args.native_only else [('tb_supervisor_mmio',[]),('tb_supervisor_mmio_cpu',[]),('tb_supervisor_mmio_cpu',['-Ptb_supervisor_mmio_cpu.REAL_FIRMWARE=1'])]
 if args.skip_native:cases=cases[:2]
 for top,flags in cases:
  label=top+('-firmware' if flags else '')+('' if args.clock_delay is None else '-phase'+str(args.clock_delay));exe=out/(label+'.vvp')
  if args.clock_delay is not None:flags=flags+[f'-P{top}.CLOCK_DELAY_NS={args.clock_delay}']
  if args.clock_high_cycles!=1:flags=flags+[f'-P{top}.CLOCK_HIGH_CYCLES={args.clock_high_cycles}'];label+='-high'+str(args.clock_high_cycles);exe=out/(label+'.vvp')
  extra=[ROOT/'src/fpga/core/sprom.v',ROOT/'src/fpga/core/spram.v',ROOT/'src/fpga/core/picovr32/picorv32.v'] if 'cpu' in top else []
  if args.verilator:
   with tempfile.TemporaryDirectory(prefix='spectrumdeck-native-') as directory:
    temp=Path(directory)
    originals=sources+extra+[ROOT/'tests'/(top+'.sv')]
    for source in originals:shutil.copy2(source,temp/source.name)
    for source in list(out.glob('*.svh'))+[out/'firmware.hex',out/'probe.hex']:shutil.copy2(source,temp/source.name)
    vf=[f.replace('-P'+top+'.','-G') for f in flags]
    with (out/(label+'-verilator-compile.log')).open('w') as log:
     subprocess.run(['verilator','--binary','--timing','-j','4','-Wno-fatal','--top-module',top,*vf,*[p.name for p in originals]],cwd=temp,stdout=log,stderr=subprocess.STDOUT,check=True)
    run=subprocess.run([str(temp/'obj_dir'/('V'+top))],cwd=temp,capture_output=True,text=True,timeout=90)
  else:
   subprocess.run(['iverilog','-g2012','-I',str(out),'-s',top,*flags,'-o',str(exe),*map(str,sources+extra),str(ROOT/'tests'/(top+'.sv'))],check=True,capture_output=True,text=True)
   run=subprocess.run(['vvp',str(exe)],cwd=out,capture_output=True,text=True,timeout=90)
  (out/(label+'.log')).write_text(run.stdout+run.stderr)
  if run.returncode or 'PASS ' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
  print(run.stdout.strip());results.append({'test':label,'result':run.stdout.strip()})
 result_name='native-startup-results' if args.native_only else 'results'
 if args.clock_delay is not None:result_name+='-phase'+str(args.clock_delay)
 if args.clock_high_cycles!=1:result_name+='-high'+str(args.clock_high_cycles)
 (out/(result_name+'.json')).write_text(json.dumps({'backend':'Verilator' if args.verilator else 'Icarus','clockDelayNs':args.clock_delay,'clockHighParentCycles':args.clock_high_cycles,'parentPeriodNs':10,'firmwareHexSHA256':hashlib.sha256((out/'firmware.hex').read_bytes()).hexdigest(),'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'src/firmware/start.S',ROOT/'src/firmware/system.ld',ROOT/'src/fpga/core/core_top.sv',ROOT/'src/fpga/core/supervisor_mmio.sv',ROOT/'src/fpga/core/reset_release.sv',ROOT/'tests/tb_supervisor_mmio.sv',ROOT/'tests/tb_supervisor_mmio_cpu.sv',ROOT/'tools/test_supervisor_mmio.py']},'tests':results,'limits':['Functional fixture; no analog/timing claim','Actual CPU and production MMIO map; peripheral values injected','Clock-delay sweep uses ideal delayed events, not fitted propagation/metastability','Firmware startup only, no full disk/SD emulation']},indent=2)+'\n')
if __name__=='__main__':main()
