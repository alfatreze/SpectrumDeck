#!/usr/bin/env python3
"""Cheap Pocket-specific RTL, QIP, SDC Prove-Before-Constrain, and firmware lint gate."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import export_quartus_input  # noqa: E402

FORBIDDEN_LEGACY_MCP_PATTERNS = (
    '{ic|cpu|*}',
    '{ic|tape|*}',
    '{ic|load}',
    '{ic|turbosound|*}',
    '{ic|u765|sbuf|*}',
    '{ic|u765|image_track_offsets_rtl_0|*}',
    '{ic|wd1793|sbuf|*}',
    '{ic|wd1793|edsk_rtl_0|*}',
    '{ic|wd1793|layout_r*}',
)


def main():
    errors = []

    skill = ROOT / '.claude/skills/analogue-pocket-dev/SKILL.md'
    if not skill.is_file():
        errors.append('missing .claude/skills/analogue-pocket-dev/SKILL.md symlink')

    bak_files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src').rglob('*.bak'))
    if bak_files:
        errors.append(f'backup files in src/: {", ".join(bak_files)}')

    # QIP self-include guard (Quartus Error 125093)
    pll_qip = ROOT / 'src/fpga/core/spectrumdeck_main_pll/spectrumdeck_main_pll.qip'
    if not pll_qip.is_file():
        errors.append('missing src/fpga/core/spectrumdeck_main_pll/spectrumdeck_main_pll.qip')
    else:
        for lineno, line in enumerate(pll_qip.read_text().splitlines(), 1):
            if 'QIP_FILE' in line and 'spectrumdeck_main_pll.qip' in line and not line.lstrip().startswith('#'):
                errors.append(f'QIP self-include in {pll_qip.relative_to(ROOT)}:{lineno}')

    # KB-009: synch_3 must only synchronize 1-bit signals unless explicitly justified.
    synch_re = re.compile(r'\bsynch_3\b(?:\s*#\s*\(([^)]*)\))?')
    width_re = re.compile(r'\.WIDTH\s*\(\s*(\d+)\s*\)')
    kb009_hits = []
    for path in sorted((ROOT / 'src/fpga').rglob('*')):
        if path.suffix not in ('.v', '.sv') or not path.is_file():
            continue
        for lineno, line in enumerate(path.read_text(errors='replace').splitlines(), 1):
            if 'synch_3' not in line or line.lstrip().startswith('//') or 'lint:allow-kb009' in line:
                continue
            m = synch_re.search(line)
            if m and m.group(1):
                wm = width_re.search(m.group(1))
                if wm and int(wm.group(1)) > 1:
                    kb009_hits.append(f'{path.relative_to(ROOT)}:{lineno} (WIDTH={wm.group(1)})')
    if kb009_hits:
        errors.append('KB-009 multi-bit synch_3: ' + ', '.join(kb009_hits))

    # Prove-Before-Constrain SDC guard: forbid unsound legacy MCPs and require # PROVED-BY:
    sdc_path = ROOT / 'src/fpga/core/core_constraints.sdc'
    sdc_lines = sdc_path.read_text(errors='replace').splitlines()
    last_proved_by = None
    in_proved_block = False
    for lineno, raw in enumerate(sdc_lines, 1):
        stripped = raw.strip()
        if not stripped:
            in_proved_block = False
            continue
        if stripped.startswith('#'):
            m = re.search(r'#\s*PROVED-BY:\s*(\S+)', stripped)
            if m:
                proof_rel = m.group(1)
                if not (ROOT / proof_rel).is_file():
                    errors.append(f'core_constraints.sdc:{lineno} references missing proof {proof_rel}')
                last_proved_by = proof_rel
                in_proved_block = True
            continue
        for pat in FORBIDDEN_LEGACY_MCP_PATTERNS:
            if pat in stripped:
                errors.append(f'core_constraints.sdc:{lineno} reintroduces unsound legacy pattern {pat}')
        if 'set_multicycle_path' in stripped and not (in_proved_block and last_proved_by):
            errors.append(f'core_constraints.sdc:{lineno} set_multicycle_path lacks # PROVED-BY: block')

    # Firmware-to-RTL contract guard (ROM aw <-> firmware.hex <-> manifest)
    manifest_path = ROOT / 'build/firmware/build-manifest.json'
    rom_kib = 0
    if manifest_path.is_file():
        try:
            manifest = export_quartus_input.validate_firmware_contract(ROOT)
            rom_kib = manifest['romBytes'] // 1024
        except Exception as exc:
            errors.append(f'firmware contract mismatch: {exc}')
    else:
        errors.append('missing build/firmware/build-manifest.json (run tools/build_firmware.py)')

    if errors:
        print('FAIL: ' + '; '.join(errors))
        return 1
    print(
        'OK: skill symlink intact, zero .bak in src/, zero multi-bit synch_3 (KB-009), '
        f'QIP clean, SDC PROVED-BY verified, {rom_kib}KiB firmware contract valid'
    )
    return 0


if __name__ == '__main__':
    sys.exit(main())
