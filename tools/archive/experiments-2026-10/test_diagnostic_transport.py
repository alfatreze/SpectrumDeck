#!/usr/bin/env python3
"""Sanitized C callback binding to the implemented relative diagnostic ABI."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'build/diagnostic-transport-c-test';out.mkdir(parents=True,exist_ok=True)
 sources=['src/companion/diagnostic_transport.c','src/companion/diagnostic_transport.h',
  'src/companion/diagnostic_transport_registers.h','src/companion/catalog_transport.c','src/companion/catalog_transport.h',
  'src/companion/catalog_reader.h','tests/diagnostic_transport_probe.c','tools/test_diagnostic_transport.py']
 fixture=out/'fixture-at-run.c';fixture.write_text((ROOT/sources[6]).read_text())
 cmd=['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion',sources[0],sources[3],str(fixture),'-o',str(out/'probe')]
 c=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(c.stdout+c.stderr)
 if c.returncode:raise SystemExit(c.stdout+c.stderr)
 r=subprocess.run([str(out/'probe')],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(r.stdout+r.stderr)
 if r.returncode or 'PASS diagnostic C callbacks' not in r.stdout:raise SystemExit(r.stdout+r.stderr)
 subprocess.run(['/opt/homebrew/opt/llvm/bin/clang','--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-ffreestanding','-Os','-fstack-usage','-Isrc/companion','-c',sources[0],'-o',str(out/'callbacks.o')],cwd=ROOT,check=True)
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 evidence={'state':'passed','result':r.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},'fixtureSHA256':sha(fixture),
  'rv32StackUsage':(out/'callbacks.su').read_text(),
  'qualification':'ASan/UBSan coordinator plus diagnostic ABI callbacks with modeled serialized register bank, and RV32I compilation. No volatile-MMIO bus implementation, actual C/Pico/APF chain, linked firmware/ROM/stack total/raster or physical/device qualification. False low-level write must mean no side effect; bounded copy-byte wait transactions required. Failed clock reads retain cached time and ownership, so deadline progress needs a working clock/read path; recovered status retries failed clock.'}
 (ROOT/'research/companion/catalog-reader/diagnostic-callback-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print(r.stdout.strip())
if __name__=='__main__':main()
