#!/usr/bin/env python3
"""Compile and run structure-aware C parser fuzzers with ASan/UBSan + mutant kills."""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'build/fuzz'
SRCS = [
    'src/companion/catalog_reader.c',
    'src/companion/controls_launch.c',
    'src/companion/native_ioctl_service.c',
]
CFLAGS = [
    '-std=c99', '-O1', '-g', '-Wall', '-Wextra',
    '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
    '-I', str(ROOT / 'src/companion'),
]


def compile_and_run(extra_sources, out_bin):
    cmd = ['clang', *CFLAGS, str(ROOT / 'tests/fuzz/fuzz_companion_parsers.c'),
           *(str(p) for p in extra_sources), '-o', str(out_bin)]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return subprocess.run(
        [str(out_bin), str(ROOT / 'fixtures/library-v1/index.bin')],
        capture_output=True, text=True, timeout=60,
    )


def run_mutant(name, target_rel, old, new):
    mdir = WORK / 'mutants' / name
    if mdir.exists():
        shutil.rmtree(mdir)
    mdir.mkdir(parents=True, exist_ok=True)
    sources = []
    mutated = False
    for rel in SRCS:
        src = ROOT / rel
        if rel == target_rel:
            text = src.read_text()
            assert old in text, f'Mutant anchor not found in {rel}: {old!r}'
            dst = mdir / src.name
            dst.write_text(text.replace(old, new, 1))
            sources.append(dst)
            mutated = True
        else:
            sources.append(src)
    assert mutated
    res = compile_and_run(sources, mdir / 'fuzz_mutant')
    return res.returncode != 0


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    res = compile_and_run([ROOT / r for r in SRCS], WORK / 'fuzz_companion_parsers')
    if res.returncode != 0:
        print(res.stdout + res.stderr)
        print('FAIL: fuzz_companion_parsers failed')
        return 1

    # Mutant 1: disable catalog_reader string_offset + string_bytes == file_bytes check
    m1 = run_mutant(
        'catalog_oob',
        'src/companion/catalog_reader.c',
        '(uint64_t)c->string_offset+c->string_bytes+nav_bytes!=c->file_bytes) return SD_CAT_INVALID;',
        '0) return SD_CAT_INVALID;',
    )
    if not m1:
        print('FAIL: catalog_reader mutant survived!')
        return 1

    # Mutant 2: allow controls_launch SDCP length under-sized vs text section
    m2 = run_mutant(
        'controls_oob',
        'src/companion/controls_launch.c',
        'if(base+v->text_bytes!=v->length) return false;',
        'if(base>v->length) return false;',
    )
    if not m2:
        print('FAIL: controls_launch mutant survived!')
        return 1

    print('OK: 9600 structure-aware fuzz cases (ASan+UBSan+PROT_NONE) passed; 2/2 mutants killed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
