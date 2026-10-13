#!/usr/bin/env python3
"""Actual PicoRV32 executing a minimal diagnostic bus assembly probe."""
import hashlib,json,subprocess,os
from pathlib import Path
from build_firmware import tool,write_hex,check_reset_vector
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'build/companion-diagnostic-bus-cpu-test';out.mkdir(parents=True,exist_ok=True)
 llvm=Path('/opt/homebrew/opt/llvm/bin')
 clang=tool('SPECTRUMDECK_CLANG','clang',[llvm/'clang']);lld=tool('SPECTRUMDECK_LLD','ld.lld',[ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld'])
 if not os.environ.get('SPECTRUMDECK_CLANG') and (llvm/'clang').is_file():
  previous=subprocess.run(['/usr/bin/clang','--target=riscv32','-march=rv32i','-mno-relax','-c','tests/firmware_diagnostic_bus_probe.S','-o',str(out/'failed-probe.o')],cwd=ROOT,capture_output=True,text=True) if not (out/'initial-apple-clang-failure.log').exists() else None
  if previous is not None:(out/'initial-apple-clang-failure.log').write_text(previous.stdout+previous.stderr)
  clang=str((llvm/'clang').resolve())
 objcopy=tool('SPECTRUMDECK_OBJCOPY','llvm-objcopy',[llvm/'llvm-objcopy']);nm=tool('SPECTRUMDECK_NM','llvm-nm',[llvm/'llvm-nm'])
 subprocess.run([clang,'--target=riscv32','-march=rv32i','-mno-relax','-c','tests/firmware_diagnostic_bus_probe.S','-o',str(out/'probe.o')],cwd=ROOT,check=True)
 subprocess.run([lld,'--no-relax','-T','src/firmware/system.ld',str(out/'probe.o'),'-o',str(out/'probe.elf')],cwd=ROOT,check=True)
 check_reset_vector(out/'probe.elf',nm)
 subprocess.run([objcopy,'--output-target=binary',str(out/'probe.elf'),str(out/'probe.bin')],check=True)
 write_hex(out/'probe.bin',out/'probe.hex',capacity=1024)
 sources=['src/fpga/core/companion_diagnostic_bus.sv','src/fpga/core/picovr32/picorv32.v','tests/tb_companion_diagnostic_bus_cpu.sv','tests/firmware_diagnostic_bus_probe.S','src/firmware/system.ld','tools/test_companion_diagnostic_bus_cpu.py','tools/build_firmware.py','src/companion/diagnostic_transport_registers.h']
 fixture=out/'fixture-at-run.sv';fixture.write_text((ROOT/sources[2]).read_text())
 c=subprocess.run(['iverilog','-g2012','-s','tb_companion_diagnostic_bus_cpu','-o',str(out/'test.vvp'),*sources[:2],str(fixture)],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(c.stdout+c.stderr)
 if c.returncode:raise SystemExit(c.stdout+c.stderr)
 r=subprocess.run(['vvp',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(r.stdout+r.stderr)
 if r.returncode or 'PASS actual Pico diagnostic bus' not in r.stdout:raise SystemExit(r.stdout+r.stderr)
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 evidence={'state':'passed','result':r.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},'probeBytes':(out/'probe.bin').stat().st_size,'generatedSHA256':{n:sha(out/n) for n in ['fixture-at-run.sv','probe.elf','probe.bin','probe.hex']},
  'initialFixtureFailure':{'reason':'Incorrect COMPRESSED_ISA parameter name in first fixture; corrected after reading actual Pico source.', 'SHA256':{n:sha(out/n) for n in ['initial-parameter-failure-fixture-at-run.sv','initial-parameter-failure-compile.log']}},
  'tools':{'clang':clang,'lld':lld,'objcopy':objcopy,'nm':nm},
  'initialToolFailure':{'reason':'Automatic clang resolution chose Apple clang without working RISC-V assembly support; recovered using installed Homebrew LLVM as existing firmware tools do.', 'SHA256':sha(out/'initial-apple-clang-failure.log') if (out/'initial-apple-clang-failure.log').exists() else None},
  'qualification':'Actual PicoRV32 RV32I assembly probe with ideal combinational test ROM and relative bus decode at synthetic0x50000000. Frontend/result/copy/time inputs modeled. Establishes held valid/ready request behavior only, not actual APF/Pico/C coordinator/production MMIO, synchronous ROM/firmware boot, physical clock/CDC/timing/device qualification.'}
 (ROOT/'research/companion/catalog-reader/diagnostic-bus-cpu-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print(r.stdout.strip())
if __name__=='__main__':main()
