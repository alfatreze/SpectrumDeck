#!/usr/bin/env python3
"""Meaningful ROM/bus/startup regressions for the baseline-repair experiment."""
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
from datetime import datetime, timezone
from build_firmware import ROOT, check_reset_vector, tool, write_hex

BASE = 'e1c5b61163b1cc8e4bc75421dc0a64921548ec5b'


def main():
    out = ROOT / 'build/tests'
    out.mkdir(parents=True, exist_ok=True)
    llvm = Path('/opt/homebrew/opt/llvm/bin')
    clang = tool('SPECTRUMDECK_CLANG', 'clang', [llvm / 'clang'])
    if not os.environ.get('SPECTRUMDECK_CLANG') and (llvm / 'clang').is_file():
        clang = str((llvm / 'clang').resolve())
    lld = tool('SPECTRUMDECK_LLD', 'ld.lld', [ROOT / 'build/toolchain/lld/23.1.1/bin/ld.lld'])
    objcopy = tool('SPECTRUMDECK_OBJCOPY', 'llvm-objcopy', [llvm / 'llvm-objcopy'])
    nm = tool('SPECTRUMDECK_NM', 'llvm-nm', [llvm / 'llvm-nm'])
    iverilog, vvp = tool('SPECTRUMDECK_IVERILOG', 'iverilog'), tool('SPECTRUMDECK_VVP', 'vvp')
    subprocess.run(['python3', str(ROOT / 'tools/build_firmware.py')], check=True)
    legacy = subprocess.check_output(['git', 'show', BASE + ':src/fpga/core/sprom.v'], cwd=ROOT, text=True)
    (out / 'sprom_legacy.v').write_text(legacy.replace('module sprom(', 'module sprom_legacy(', 1))
    rng = random.Random(0x17E6DA42)
    (out / 'rom-fixture.hex').write_text('\n'.join(f'{rng.getrandbits(32):08x}' for _ in range(256)) + '\n')
    subprocess.run([clang, '--target=riscv32', '-march=rv32imc', '-mno-relax', '-c', str(ROOT / 'tests/firmware_probe.S'), '-o', str(out / 'probe.o')], check=True)
    subprocess.run([lld, '--no-relax', '-T', str(ROOT / 'src/firmware/system.ld'), str(out / 'probe.o'), '-o', str(out / 'probe.elf')], check=True)
    check_reset_vector(out / 'probe.elf', nm)
    subprocess.run([objcopy, '--output-target=binary', str(out / 'probe.elf'), str(out / 'probe.bin')], check=True)
    write_hex(out / 'probe.bin', out / 'probe.hex')
    shutil.copyfile(ROOT / 'build/firmware/firmware.hex', out / 'firmware.hex')
    rom_sources = [str(out / 'sprom_legacy.v'), str(ROOT / 'src/fpga/core/sprom.v')]
    cpu_sources = rom_sources + [str(ROOT / 'src/fpga/core/spram.v'), str(ROOT / 'src/fpga/core/picovr32/picorv32.v'), str(ROOT / 'tests/tb_pico_rom.sv')]
    cases = [
        ('rom-equivalence', 'tb_sprom', [], rom_sources + [str(ROOT / 'tests/tb_sprom.sv')]),
        ('cpu-fetch-and-data', 'tb_pico_rom', [], cpu_sources),
        ('rom-clock-probe', 'tb_pico_rom', ['-Ptb_pico_rom.COMPARE_ROM_CLOCK=1'], cpu_sources),
        ('rom-clock-firmware', 'tb_pico_rom', ['-Ptb_pico_rom.COMPARE_ROM_CLOCK=1', '-Ptb_pico_rom.REAL_FIRMWARE=1'], cpu_sources),
        ('rom-clock-production-ready-probe', 'tb_pico_rom', ['-Ptb_pico_rom.COMPARE_ROM_CLOCK=1', '-Ptb_pico_rom.VARIED_WAITS=0'], cpu_sources),
        ('rom-clock-production-ready-firmware', 'tb_pico_rom', ['-Ptb_pico_rom.COMPARE_ROM_CLOCK=1', '-Ptb_pico_rom.VARIED_WAITS=0', '-Ptb_pico_rom.REAL_FIRMWARE=1'], cpu_sources),
        ('actual-firmware-startup', 'tb_pico_rom', ['-Ptb_pico_rom.REAL_FIRMWARE=1'], cpu_sources),
        ('actual-ram-clock-probe', 'tb_pico_rom', ['-Ptb_pico_rom.COMPARE_RAM=1'], cpu_sources),
        ('actual-ram-clock-firmware', 'tb_pico_rom', ['-Ptb_pico_rom.COMPARE_RAM=1', '-Ptb_pico_rom.REAL_FIRMWARE=1'], cpu_sources),
        ('actual-ram-production-ready-probe', 'tb_pico_rom', ['-Ptb_pico_rom.COMPARE_RAM=1', '-Ptb_pico_rom.VARIED_WAITS=0'], cpu_sources),
        ('actual-ram-production-ready-firmware', 'tb_pico_rom', ['-Ptb_pico_rom.COMPARE_RAM=1', '-Ptb_pico_rom.VARIED_WAITS=0', '-Ptb_pico_rom.REAL_FIRMWARE=1'], cpu_sources),
    ]
    results = []
    for name, top, flags, sources in cases:
        executable = out / (name + '.vvp')
        compile_result = subprocess.run([iverilog, '-g2012', '-s', top, *flags, '-o', str(executable), *sources], cwd=out, capture_output=True, text=True)
        (out / (name + '-compile.log')).write_text(compile_result.stdout + compile_result.stderr)
        if compile_result.returncode:
            raise SystemExit(compile_result.stdout + compile_result.stderr)
        result = subprocess.run([vvp, str(executable)], cwd=out, capture_output=True, text=True, timeout=180)
        (out / (name + '.log')).write_text(result.stdout + result.stderr)
        if result.returncode or 'PASS ' not in result.stdout:
            raise SystemExit(result.stdout + result.stderr)
        results.append({'name': name, 'result': result.stdout.strip()})
        print(result.stdout.strip(), flush=True)
    archived = ROOT / 'research/spectrumdeck-firmware.elf'
    if archived.exists():
        try:
            check_reset_vector(archived, nm)
        except SystemExit as error:
            results.append({'name': 'reject-archived-invalid-reset-vector', 'result': str(error)})
            print('PASS guard: earlier diagnostic ELF rejected', flush=True)
        else:
            raise SystemExit('Expected the preserved diagnostic ELF to fail the reset-vector guard')
    report = {
        'checkedAtUTC': datetime.now(timezone.utc).isoformat(),
        'baselineCommit': BASE,
        'firmwareHexSHA256': hashlib.sha256((out / 'firmware.hex').read_bytes()).hexdigest(),
        'cases': results,
        'limits': ['RAM starts at zero in the CPU harness', 'APF/ULA/audio/media not simulated',
                   'Clock ratio modeled as 16:1; no physical pin or timing proof', 'No Pocket test'],
    }
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
