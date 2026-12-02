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
UI_SRCS = [
    'src/companion/catalog_reader.c',
    'src/companion/view_core.c',
    'src/companion/sd_gfx.c',
    'src/companion/sd_font_art.c',
    'src/companion/sd_save_store.c',
    'src/companion/sd_input_router.c',
    'src/companion/sd_m4_views.c',
    'src/companion/sd_shell.c',
]
M4_SRCS = [
    'src/companion/sd_save_store.c',
    'src/companion/sd_input_router.c',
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


def compile_and_run_ui(extra_sources, out_bin):
    cmd = ['clang', *CFLAGS, str(ROOT / 'tests/fuzz/fuzz_companion_ui.c'),
           *(str(p) for p in extra_sources), '-o', str(out_bin)]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return subprocess.run(
        [str(out_bin), str(ROOT / 'fixtures/library-v1'), str(ROOT / 'assets/fonts/spectrumdeck-v1')],
        capture_output=True, text=True, timeout=60,
    )


def compile_and_run_m4(extra_sources, out_bin):
    cmd = ['clang', *CFLAGS, str(ROOT / 'tests/fuzz/fuzz_m4_runtime.c'),
           *(str(p) for p in extra_sources), '-o', str(out_bin)]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return subprocess.run([str(out_bin)], capture_output=True, text=True, timeout=60)


def run_mutant(name, target_rel, old, new, src_list=SRCS, runner=compile_and_run):
    mdir = WORK / 'mutants' / name
    if mdir.exists():
        shutil.rmtree(mdir)
    mdir.mkdir(parents=True, exist_ok=True)
    sources = []
    mutated = False
    for rel in src_list:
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
    res = runner(sources, mdir / 'fuzz_mutant')
    return res.returncode != 0


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    res = compile_and_run([ROOT / r for r in SRCS], WORK / 'fuzz_companion_parsers')
    if res.returncode != 0:
        print(res.stdout + res.stderr)
        print('FAIL: fuzz_companion_parsers failed')
        return 1
    ui_res = compile_and_run_ui([ROOT / r for r in UI_SRCS], WORK / 'fuzz_companion_ui')
    if ui_res.returncode != 0:
        print(ui_res.stdout + ui_res.stderr)
        print('FAIL: fuzz_companion_ui failed')
        return 1

    m4_res = compile_and_run_m4([ROOT / r for r in M4_SRCS], WORK / 'fuzz_m4_runtime')
    if m4_res.returncode != 0:
        print(m4_res.stdout + m4_res.stderr)
        print('FAIL: fuzz_m4_runtime failed')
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

    # Mutant 3: disable view_core cover reuse match (forces redundant cover reload on view switch)
    m3 = run_mutant(
        'view_cover_reuse',
        'src/companion/view_core.c',
        'return sd_memcmp(vm->cover_reuse_id, id, 16u) == 0;',
        'return false;',
        src_list=UI_SRCS, runner=compile_and_run_ui,
    )
    if not m3:
        print('FAIL: view_cover_reuse mutant survived!')
        return 1

    # Mutant 4: disable SDEKART1 tile CRC verification
    m4 = run_mutant(
        'art_crc_bypass',
        'src/companion/sd_font_art.c',
        'if ((crc ^ 0xFFFFFFFFu) != tile_crc) {',
        'if (false) {',
        src_list=UI_SRCS, runner=compile_and_run_ui,
    )
    if not m4:
        print('FAIL: art_crc_bypass mutant survived!')
        return 1

    # Mutant 5: disable sd_save_store payload CRC32 check
    m5 = run_mutant(
        'save_crc_bypass',
        'src/companion/sd_save_store.c',
        'if ((~crc) != pcrc) return false;',
        'if (false) return false;',
        src_list=M4_SRCS, runner=compile_and_run_m4,
    )
    if not m5:
        print('FAIL: save_crc_bypass mutant survived!')
        return 1

    # Mutant 6: bypass sd_input_router neutral_required gate
    m6 = run_mutant(
        'router_neutral_bypass',
        'src/companion/sd_input_router.c',
        'if (r->neutral_required) {',
        'if (false && r->neutral_required) {',
        src_list=M4_SRCS, runner=compile_and_run_m4,
    )
    if not m6:
        print('FAIL: router_neutral_bypass mutant survived!')
        return 1

    print('OK: 9600+2000+4000 structure-aware fuzz cases (ASan+UBSan+PROT_NONE) passed; 6/6 mutants killed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
