#!/usr/bin/env python3
"""Bounded application/recovery loop over real parser and modeled transport."""
import hashlib,json,subprocess
from pathlib import Path
from test_catalog_reader import synthetic
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'build/diagnostic-application-test';out.mkdir(parents=True,exist_ok=True)
 sources=['src/companion/diagnostic_application.c','src/companion/diagnostic_application.h','src/companion/catalog_transport.c','src/companion/catalog_transport.h','src/companion/catalog_reader.c','src/companion/catalog_reader.h','tests/diagnostic_application_probe.c','tools/test_diagnostic_application.py','tools/test_catalog_reader.py','tools/catalog.py','src/companion/diagnostic_input.c','src/companion/diagnostic_input.h']
 for count in (0,1):(out/f'catalog{count}.bin').write_bytes(synthetic(count))
 fixture=out/'fixture-at-run.c';fixture.write_text((ROOT/sources[6]).read_text())
 c=subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion',sources[0],sources[2],sources[4],sources[10],str(fixture),'-o',str(out/'probe')],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(c.stdout+c.stderr)
 if c.returncode:raise SystemExit(c.stdout+c.stderr)
 r=subprocess.run([str(out/'probe'),str(out/'catalog1.bin'),str(out/'catalog0.bin')],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(r.stdout+r.stderr)
 if r.returncode or 'PASS diagnostic application' not in r.stdout:raise SystemExit(r.stdout+r.stderr)
 subprocess.run(['/opt/homebrew/opt/llvm/bin/clang','--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-ffreestanding','-Os','-fstack-usage','-Isrc/companion','-c',sources[0],'-o',str(out/'application.o')],cwd=ROOT,check=True)
 subprocess.run(['/opt/homebrew/opt/llvm/bin/clang','--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-ffreestanding','-Os','-fstack-usage','-Isrc/companion','-c',sources[10],'-o',str(out/'input.o')],cwd=ROOT,check=True)
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 evidence={'state':'passed','result':r.stdout.strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},'fixtureSHA256':sha(fixture),'catalogSHA256':{f'catalog{n}.bin':sha(out/f'catalog{n}.bin') for n in (0,1)},'rv32StackUsage':(out/'application.su').read_text(),'rv32InputStackUsage':(out/'input.su').read_text(),
 'qualification':'Host ASan/UBSan real parser/coordinator with modeled transport plus RV32I application compilation. No actual application/Pico/APF/raster/frame deadline/device or physical qualification. Parser callback budget explicit; one extra bounded transport service can privately copy up to256 bytes. Publication lifetime and drained transport init remain caller contracts.'}
 (ROOT/'research/companion/catalog-reader/diagnostic-application-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print(r.stdout.strip())
if __name__=='__main__':main()
