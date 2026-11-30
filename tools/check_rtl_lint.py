#!/usr/bin/env python3
"""Cheap Pocket-specific RTL and repository lint gate (KB-009, skill symlink, .bak check)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    errors = []

    skill = ROOT / '.claude/skills/analogue-pocket-dev/SKILL.md'
    if not skill.is_file():
        errors.append('missing .claude/skills/analogue-pocket-dev/SKILL.md symlink')

    bak_files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src').rglob('*.bak'))
    if bak_files:
        errors.append(f'backup files in src/: {", ".join(bak_files)}')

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

    if errors:
        print('FAIL: ' + '; '.join(errors))
        return 1
    print('OK: skill symlink intact, zero .bak in src/, zero multi-bit synch_3 violations (KB-009)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
