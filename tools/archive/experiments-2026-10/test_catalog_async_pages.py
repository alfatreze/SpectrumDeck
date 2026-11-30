#!/usr/bin/env python3
"""Sanitized bounded deferred page reads; no APF/device qualification."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

def main():
    sources = ['src/companion/catalog_reader.c', 'src/companion/catalog_reader.h',
               'tests/catalog_async_page_probe.c', 'tools/test_catalog_async_pages.py']
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-async-pages-') as directory:
        out = Path(directory)
        exe = out / 'probe'
        subprocess.run(['clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
                        '-fsanitize=address,undefined', '-Isrc/companion', sources[0], sources[2],
                        '-o', str(exe)], cwd=ROOT, check=True)
        result = subprocess.check_output([str(exe)], text=True).strip()
        subprocess.run(['/opt/homebrew/opt/llvm/bin/clang', '--target=riscv32-unknown-elf', '-march=rv32i', '-mabi=ilp32',
                        '-ffreestanding', '-Os', '-fstack-usage', '-c', sources[0],
                        '-o', str(out/'reader.o')], cwd=ROOT, check=True)
        evidence = {'state': 'passed', 'result': result,
                    'sourceSHA256': {n: hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sources},
                    'rv32StackUsage': (out/'reader.su').read_text(),
                    'qualification': 'Host ASan/UBSan and RV32I compile only. Deferred five-row page continuation; asynchronous cache integration and APF buffer/deadline/drain adapter remain separate. Partial output unpublished until OK; cancel does not drain transport.'}
        (ROOT/'research/companion/catalog-reader/async-page-results.json').write_text(json.dumps(evidence, indent=2)+'\n')
        print(result)

if __name__ == '__main__':
    main()
