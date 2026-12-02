#!/usr/bin/env python3
"""Build upstream supervisor firmware and reject an invalid hardware reset vector."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
ROM_BYTES = 64 * 1024


def tool(env, name, candidates=()):
    value = os.environ.get(env) or shutil.which(name)
    if not value:
        value = next((str(p) for p in candidates if p.is_file()), None)
    if not value:
        raise SystemExit(f"Missing {name}; set {env} to an installed executable")
    # Driver mode can depend on argv[0] (ld.lld is a symlink to generic lld).
    return str(Path(value).absolute())


def check_reset_vector(elf, nm):
    data = elf.read_bytes()
    if data[:6] != b'\x7fELF\x01\x01' or struct.unpack_from('<H', data, 18)[0] != 243:
        raise SystemExit('Expected a little-endian ELF32 RISC-V executable')
    entry = struct.unpack_from('<I', data, 24)[0]
    symbols = {}
    for line in subprocess.check_output([nm, '--defined-only', str(elf)], text=True).splitlines():
        fields = line.split()
        if len(fields) == 3:
            symbols[fields[2]] = int(fields[0], 16)
    if entry != 0 or symbols.get('_start') != 0:
        raise SystemExit(f"Unsafe reset vector: ELF entry={entry:#x}, _start={symbols.get('_start')}; PicoRV32 starts at 0")
    return entry


def write_hex(binary, destination, capacity=ROM_BYTES):
    data = binary.read_bytes()
    if not data or len(data) > capacity or capacity % 16:
        raise SystemExit(f'Invalid firmware size {len(data)} for {capacity}-byte ROM')
    data = data.ljust(capacity, b'\0')
    words = [f'{int.from_bytes(data[i:i+4], "little"):08x}' for i in range(0, capacity, 4)]
    destination.write_text('\n'.join(' '.join(words[i:i+4]) for i in range(0, len(words), 4)) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'build/firmware')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    llvm = Path('/opt/homebrew/opt/llvm/bin')
    clang = tool('SPECTRUMDECK_CLANG', 'clang', [llvm / 'clang'])
    # Apple's clang may lack this target; prefer Homebrew LLVM unless overridden.
    if not os.environ.get('SPECTRUMDECK_CLANG') and (llvm / 'clang').is_file():
        clang = str((llvm / 'clang').resolve())
    lld = tool('SPECTRUMDECK_LLD', 'ld.lld', [llvm / 'ld.lld', ROOT / 'build/toolchain/lld/23.1.1/bin/ld.lld'])
    objcopy = tool('SPECTRUMDECK_OBJCOPY', 'llvm-objcopy', [llvm / 'llvm-objcopy'])
    nm = tool('SPECTRUMDECK_NM', 'llvm-nm', [llvm / 'llvm-nm'])
    src = ROOT / 'src/firmware'
    comp = ROOT / 'src/companion'
    common_flags = ['--target=riscv32', '-march=rv32imc', '-std=c99', '-Oz', '-flto',
                    '-ffunction-sections', '-fdata-sections', '-fno-builtin',
                    '-mno-relax', '-Wall', '-Werror']
    comp_sources = [
        src / 'companion_bridge.c',
        comp / 'catalog_reader.c',
        comp / 'view_core.c',
        comp / 'sd_gfx.c',
        comp / 'sd_font_art.c',
        comp / 'sd_save_store.c',
        comp / 'sd_input_router.c',
        comp / 'sd_m4_views.c',
        comp / 'sd_shell.c',
    ]
    objs = [out / 'start.o', out / 'main.o']
    commands = [
        [clang, *common_flags, '-c', str(src / 'main.c'), '-o', str(out / 'main.o')],
        [clang, '--target=riscv32', '-march=rv32imc', '-mno-relax', '-Wall', '-Werror', '-c', str(src / 'start.S'), '-o', str(out / 'start.o')],
    ]
    for s in comp_sources:
        obj = out / (s.stem + '.o')
        objs.append(obj)
        commands.append([clang, *common_flags, '-I', str(comp), '-c', str(s), '-o', str(obj)])
    commands.append([lld, '--no-relax', '--gc-sections', '-T', str(src / 'system.ld'),
                     *(str(o) for o in objs), '-o', str(out / 'firmware.elf'), '-Map=' + str(out / 'firmware.map')])
    commands.append([objcopy, '--keep-section=.text', '--keep-section=.data', '--output-target=binary',
                     str(out / 'firmware.elf'), str(out / 'firmware.bin')])
    for command in commands:
        subprocess.run(command, cwd=src, check=True)
    check_reset_vector(out / 'firmware.elf', nm)
    syms = {}
    for line in subprocess.check_output([nm, '--defined-only', str(out / 'firmware.elf')], text=True).splitlines():
        parts = line.split()
        if len(parts) == 3:
            syms[parts[2]] = int(parts[0], 16)
    ram_used = syms.get('_bss_end', 0) - syms.get('_data_start', 0)
    write_hex(out / 'firmware.bin', out / 'firmware.hex')
    shutil.copyfile(out / 'firmware.hex', src / 'firmware.hex')
    inputs = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
              for folder in (src, comp)
              for p in sorted(folder.iterdir()) if p.suffix in {'.c', '.h', '.S', '.ld'}}
    manifest = {
        'builtAtUTC': datetime.now(timezone.utc).isoformat(),
        'tools': {name: subprocess.check_output([value, '--version'], text=True).splitlines()[0]
                  for name, value in [('clang', clang), ('lld', lld), ('objcopy', objcopy)]},
        'commands': commands, 'sourceSHA256': inputs,
        'resetVector': 0, 'binaryBytes': (out / 'firmware.bin').stat().st_size,
        'ramBytes': ram_used, 'ramCapacity': 32 * 1024,
        'romBytes': ROM_BYTES, 'padding': f'zero-filled to complete {ROM_BYTES // 1024}KB ROM',
        'firmwareHexSHA256': hashlib.sha256((out / 'firmware.hex').read_bytes()).hexdigest(),
    }
    (out / 'build-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f"Firmware built: rom={manifest['binaryBytes']}/{ROM_BYTES}B ram={ram_used}/32768B; _start/ELF entry verified at 0")


if __name__ == '__main__':
    main()
