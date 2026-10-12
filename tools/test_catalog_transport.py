#!/usr/bin/env python3
"""Sanitized bounded deferred transport ownership; no APF/device qualification."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

def main():
    sources = ['src/companion/catalog_transport.c', 'src/companion/catalog_transport.h',
               'tests/catalog_transport_probe.c', 'tools/test_catalog_transport.py',
               'src/companion/catalog_reader.c', 'src/companion/catalog_reader.h',
               'tests/catalog_transport_catalog_probe.c']
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-catalog-transport-') as directory:
        out = Path(directory)
        exe = out / 'probe'
        subprocess.run(['clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
                        '-fsanitize=address,undefined', '-Isrc/companion', sources[0], sources[2],
                        '-o', str(exe)], cwd=ROOT, check=True)
        result = subprocess.check_output([str(exe)], text=True).strip()
        integrated = out / 'integrated'
        subprocess.run(['clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
                        '-fsanitize=address,undefined', '-Isrc/companion', sources[0], sources[4], sources[6],
                        '-o', str(integrated)], cwd=ROOT, check=True)
        integration = subprocess.check_output([str(integrated)], text=True).strip()
        subprocess.run(['/opt/homebrew/opt/llvm/bin/clang', '--target=riscv32-unknown-elf', '-march=rv32i', '-mabi=ilp32',
                        '-ffreestanding', '-Os', '-fstack-usage', '-c', sources[0],
                        '-o', str(out/'reader.o')], cwd=ROOT, check=True)
        evidence = {'state': 'passed', 'result': result, 'parserIntegration': integration,
                    'sourceSHA256': {n: hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sources},
                    'rv32StackUsage': (out/'reader.su').read_text(),
                    'sourceReviewSHA256': {n: hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in
                        ['src/firmware/host.h', 'src/fpga/core/core_top.sv', 'docs/CATALOG_TRANSPORT.md']},
                    'qualification': 'Host ASan/UBSan and RV32I compile only. Bounded coordinator with modeled transport hooks; actual APF/MMIO buffer, byte-count and idle binding remains missing and requires RTL/interface qualification. Partial output unpublished until OK; cancel alone does not drain; service retains ownership until observed idle.'}
        (ROOT/'research/companion/catalog-reader/transport-results.json').write_text(json.dumps(evidence, indent=2)+'\n')
        print(result)

if __name__ == '__main__':
    main()
