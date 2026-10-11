#!/usr/bin/env python3
"""Standalone boot decisions: sanitizer checks and freestanding RV32I compile."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CLANG = '/opt/homebrew/opt/llvm/bin/clang'


def main():
    sources = [ROOT / 'src/companion/boot_session.c',
               ROOT / 'src/companion/boot_session.h', ROOT / 'tests/boot_session_probe.c']
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-boot-') as directory:
        temp = Path(directory)
        common = ['-Wall', '-Wextra', '-Werror', '-I' + str(sources[0].parent)]
        subprocess.run([CLANG, '-std=c11', '-O1', '-g', '-fsanitize=address,undefined',
                        *common, str(sources[0]), str(sources[2]), '-o', str(temp / 'probe')], check=True)
        result = subprocess.check_output([str(temp / 'probe')], text=True).strip()
        subprocess.run([CLANG, '--target=riscv32-unknown-elf', '-march=rv32i', '-mabi=ilp32',
                        '-Os', '-ffreestanding', '-fno-builtin', '-fstack-usage', *common,
                        '-c', str(sources[0]), '-o', str(temp / 'boot_session.o')], check=True)
        undefined = subprocess.check_output([str(Path(CLANG).with_name('llvm-nm')),
                                             '-u', str(temp / 'boot_session.o')], text=True)
        if undefined.strip():
            raise AssertionError('Unexpected runtime dependencies: ' + undefined)
        report = {'result': result, 'sanitizers': 'address,undefined',
                  'riscv32': 'RV32I object compiled; no undefined runtime symbols',
                  'stackUsage': (temp / 'boot_session.su').read_text(),
                  'sourceSHA256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in sources},
                  'qualification': 'Standalone decisions only; no APF transport, guest reset wiring or Pocket validation'}
    output = ROOT / 'research/companion/boot-session'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'test-results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
