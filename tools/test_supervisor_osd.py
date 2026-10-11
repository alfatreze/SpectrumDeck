#!/usr/bin/env python3
"""Exercise real PicoRV32 through extracted production OSD/ready/mux wiring."""
from pathlib import Path
import hashlib,json,re,shutil,subprocess,tempfile
from build_firmware import tool,write_hex,check_reset_vector
ROOT=Path(__file__).resolve().parents[1]
def validate_wiring(wiring):
 if wiring.count('.clock_a(clk_pico)')!=1 or wiring.count('.clock_b(pix_clk)')!=1:
  raise ValueError('OSD RAM clock ownership changed')
def main():
 out=ROOT/'build/osd-supervisor-test';out.mkdir(exist_ok=True)
 core=(ROOT/'src/fpga/core/core_top.sv').read_text()
 start=core.index('// CPU-owned registered byte port;');end=core.index('// MMIO words are banked',start)
 wiring=core[start:end]
 validate_wiring(wiring)
 ready=core[core.index('  always @(posedge clk_pico) begin'):core.index('\n  picorv32 #(')]
 start=core.index('always_comb begin\n    case (pico_address[31:28])');end=core.index('\n/*',start)
 mux=core[start:end]
 (out/'osd-wiring-under-test.svh').write_text(wiring)
 (out/'ready-under-test.svh').write_text(ready)
 (out/'mux-under-test.svh').write_text(mux)
 llvm=Path('/opt/homebrew/opt/llvm/bin')
 clang=tool('SPECTRUMDECK_CLANG','clang',[llvm/'clang'])
 if (llvm/'clang').is_file():clang=str((llvm/'clang').resolve())
 lld=tool('SPECTRUMDECK_LLD','ld.lld',[ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld'])
 objcopy=tool('SPECTRUMDECK_OBJCOPY','llvm-objcopy',[llvm/'llvm-objcopy'])
 nm=tool('SPECTRUMDECK_NM','llvm-nm',[llvm/'llvm-nm'])
 subprocess.run([clang,'--target=riscv32','-march=rv32imc','-mno-relax','-c',str(ROOT/'tests/firmware_osd_probe.S'),'-o',str(out/'probe.o')],check=True)
 subprocess.run([lld,'--no-relax','-T',str(ROOT/'src/firmware/system.ld'),str(out/'probe.o'),'-o',str(out/'probe.elf')],check=True)
 check_reset_vector(out/'probe.elf',nm)
 subprocess.run([objcopy,'--output-target=binary',str(out/'probe.elf'),str(out/'probe.bin')],check=True)
 write_hex(out/'probe.bin',out/'probe.hex');shutil.copy2(ROOT/'src/firmware/firmware.hex',out/'firmware.hex')
 sources=[ROOT/'src/fpga/core/supervisor_osd_port.sv',ROOT/'src/fpga/core/sprom.v',ROOT/'src/fpga/core/spram.v',ROOT/'src/fpga/core/picovr32/picorv32.v',ROOT/'tests/osdram_registered_model.sv',ROOT/'tests/tb_supervisor_osd_cpu.sv']
 font=(ROOT/'src/firmware/charfontb.h').read_text()
 glyphs=[[int(v,16) for v in re.findall(r'0x[0-9a-fA-F]+',m)] for m in re.findall(r'\{([^{}]+)\}',font)]
 assert 139<len(glyphs)<=256 and all(len(g)==8 for g in glyphs)
 (out/'border-expected.hex').write_text('\n'.join(f'{v:02x}' for c in (134,136,139,138) for v in glyphs[c])+'\n')
 results=[]
 # Small protocol cases and deliberate production-wiring corruptions.
 protocol_sources=[sources[0],sources[4],ROOT/'tests/tb_supervisor_osd_port.sv']
 for mutation in ('none','stale-address','premature-ready'):
  changed=wiring
  if mutation=='stale-address':changed=changed.replace('.address_a(osd_ram_address)',".address_a(12'b0)")
  if mutation=='premature-ready':changed=changed.replace('.response_ready(osd_response_ready)', '.response_ready()')+"\nassign osd_response_ready=1'b1;\n"
  (out/'osd-wiring-under-test.svh').write_text(changed)
  exe=out/f'protocol-{mutation}.vvp'
  subprocess.run(['iverilog','-g2012','-I',str(out),'-s','tb_supervisor_osd_port','-o',str(exe),*map(str,protocol_sources)],check=True,capture_output=True,text=True)
  run=subprocess.run(['vvp',str(exe)],cwd=out,capture_output=True,text=True,timeout=20)
  (out/f'protocol-{mutation}.log').write_text(run.stdout+run.stderr)
  if mutation=='none' and (run.returncode or 'PASS' not in run.stdout):raise SystemExit(run.stdout+run.stderr)
  if mutation!='none' and (not run.returncode or 'FATAL' not in run.stdout):raise SystemExit('Negative control did not fail: '+mutation)
  results.append({'mutation':mutation,'exit':run.returncode,'output':run.stdout.strip()})
 # Wrong clock is an ownership error even when an ideal faster RAM appears to
 # return correct bytes; require the extracted clock connection explicitly.
 wrong_clock=wiring.replace('.clock_a(clk_pico)', '.clock_a(clk_sys)')
 try:validate_wiring(wrong_clock)
 except ValueError:pass
 else:raise AssertionError('Wrong clock guard failed')
 results.append({'mutation':'wrong-clock','result':'rejected by production clock ownership guard'})
 (out/'osd-wiring-under-test.svh').write_text(wiring)
 for native,graphics in ((0,0),(1,0),(1,1)):
  label=f"{native}-graphics{graphics}"
  with tempfile.TemporaryDirectory(prefix='spectrumdeck-osd-') as directory:
   temp=Path(directory)
   for p in sources+list(out.glob('*.svh'))+list(out.glob('*.hex')):shutil.copy2(p,temp/p.name)
   with (out/f'compile-{label}.log').open('w') as log:
    subprocess.run(['verilator','--binary','--timing','-j','4','-Wno-fatal','--top-module','tb_supervisor_osd_cpu',f'-GREAL_FIRMWARE={native}',f'-GNATIVE_GRAPHICS={graphics}',*[p.name for p in sources]],cwd=temp,stdout=log,stderr=subprocess.STDOUT,check=True)
   run=subprocess.run([str(temp/'obj_dir/Vtb_supervisor_osd_cpu')],cwd=temp,capture_output=True,text=True,timeout=90)
   (out/f'run-{label}.log').write_text(run.stdout+run.stderr)
   if run.returncode or 'PASS ' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
   print(run.stdout.strip());results.append(run.stdout.strip())
 (out/'results.json').write_text(json.dumps({'tests':results,'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources+[ROOT/'src/fpga/core/core_top.sv',ROOT/'src/fpga/core/osdram.v',ROOT/'tests/firmware_osd_probe.S',ROOT/'tests/tb_supervisor_osd_port.sv',ROOT/'src/firmware/charfontb.h',ROOT/'src/firmware/main.c',ROOT/'src/firmware/firmware.hex',Path(__file__)]},'limits':['Registered functional RAM model, not vendor simulation or fitted signoff','Native MMIO peripherals stubbed; startup and first menu/corner glyph check only','No mixed-port collision or initializer qualification']},indent=2)+'\n')
if __name__=='__main__':main()
