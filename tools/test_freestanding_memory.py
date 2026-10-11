#!/usr/bin/env python3
"""Sanitizer and RV32IMC dependency checks for the real copy runtime."""
import hashlib,json,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LLVM=Path('/opt/homebrew/opt/llvm/bin')
def main():
    source=ROOT/'src/companion/freestanding_memory.c';fixture=ROOT/'tests/freestanding_memory_probe.c'
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-memory-') as d:
        out=Path(d);common=['-ffreestanding','-fno-builtin','-Wall','-Wextra','-Werror']
        subprocess.run([str(LLVM/'clang'),'-O1','-fsanitize=address,undefined',*common,str(source),str(fixture),'-o',str(out/'test')],check=True)
        result=subprocess.check_output([str(out/'test')],text=True).strip()
        subprocess.run([str(LLVM/'clang'),'--target=riscv32','-march=rv32imc','-Os',*common,'-c',str(source),'-o',str(out/'memory.o')],check=True)
        undefined=subprocess.check_output([str(LLVM/'llvm-nm'),'-u',str(out/'memory.o')],text=True)
        if undefined.strip():raise RuntimeError('Recursive/runtime dependency: '+undefined)
        report={'result':result,'sanitizers':'address,undefined','target':'RV32IMC, no undefined symbols','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (source,fixture)},'qualification':'Copy runtime only; no firmware boot or hardware integration'}
    dest=ROOT/'research/companion/firmware-budget';dest.mkdir(parents=True,exist_ok=True)
    (dest/'memory-test.json').write_text(json.dumps(report,indent=2)+'\n');print(result)
if __name__=='__main__':main()
