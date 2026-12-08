#!/usr/bin/env python3
"""Build SpectrumDeck's prebuilt ZXDB control lookup table from a ZXDB MySQL dump.

Reads `ZXDB_mysql.sql.zip` (or an extracted `.sql` dump) and writes:
  - `<out-dir>/zxdb-controls.v1.tsv` (normalized, deduplicated, sorted TSV)

ZXDB data is licensed under ODbL 1.0 (https://github.com/zxdb/ZXDB).
"""
import argparse
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'tools') not in sys.path:
    sys.path.insert(0, str(ROOT / 'tools'))

from catalog import PRESET_SCHEMES, normalize_title

ZX_SPECTRUM_MACHINES = frozenset({1, 2, 3, 4, 5, 7, 8, 9, 10, 14, 15})
SOFTWARE_GENRE_MIN = 1
SOFTWARE_GENRE_MAX = 69
GAME_GENRE_MAX = 33

# ZXDB tagtype_id='Q' (Control Option) -> SpectrumDeck SD_PRESET_* IDs.
ZXDB_TAG_TO_PRESET = {
    9004: 0,  # Kempston Joystick -> SD_PRESET_KEMPSTON
    9002: 1,  # Interface 2 (right) -> SD_PRESET_SINCLAIR_1 (6,7,8,9,0)
    9001: 2,  # Interface 2 (left)  -> SD_PRESET_SINCLAIR_2 (1,2,3,4,5)
    9003: 3,  # Cursor            -> SD_PRESET_CURSOR     (5,6,7,8,0)
    9005: 4,  # Redefineable keys -> SD_PRESET_QAOP_SPACE (fallback)
}

PRESET_PRIORITY = (0, 1, 3, 2, 4)


def parse_sql_tuple(line):
    """Parse a single MySQL `VALUES (...)` tuple line into Python values."""
    s = line.strip()
    if not s.startswith('('):
        return None
    i = 1
    n = len(s)
    vals = []
    while i < n:
        while i < n and s[i] in ' \t':
            i += 1
        if i >= n:
            break
        if s[i] == "'":
            i += 1
            out = []
            while i < n:
                c = s[i]
                if c == '\\':
                    i += 1
                    if i < n:
                        esc = s[i]
                        out.append({'n': '\n', 'r': '\r', 't': '\t', '0': '\0'}.get(esc, esc))
                        i += 1
                elif c == "'":
                    i += 1
                    if i < n and s[i] == "'":
                        out.append("'")
                        i += 1
                    else:
                        break
                else:
                    out.append(c)
                    i += 1
            vals.append(''.join(out))
        else:
            j = i
            while j < n and s[j] not in ',)':
                j += 1
            tok = s[i:j].strip()
            if tok == 'NULL':
                vals.append(None)
            else:
                try:
                    vals.append(int(tok))
                except ValueError:
                    vals.append(tok)
            i = j
        while i < n and s[i] in ' \t':
            i += 1
        if i < n and s[i] == ',':
            i += 1
        elif i < n and s[i] == ')':
            break
    return vals


def pick_presets(tag_ids):
    """Map ZXDB control tag IDs to (primary_preset, secondary_preset) or None."""
    presets = {ZXDB_TAG_TO_PRESET[tid] for tid in tag_ids if tid in ZXDB_TAG_TO_PRESET}
    if not presets:
        return None
    ordered = [p for p in PRESET_PRIORITY if p in presets]
    primary = ordered[0]
    secondary = ordered[1] if len(ordered) > 1 else 255
    return primary, secondary


def _open_sql_stream(sql_zip=None, sql_path=None):
    if sql_zip is not None:
        zf = zipfile.ZipFile(sql_zip, 'r')
        sql_names = [n for n in zf.namelist() if n.endswith('.sql')]
        if not sql_names:
            zf.close()
            raise ValueError(f'No .sql file found inside {sql_zip}')
        raw = zf.open(sql_names[0], 'r')
        return zf, io.TextIOWrapper(raw, encoding='utf-8', errors='replace')
    if sql_path is not None:
        return None, Path(sql_path).open('r', encoding='utf-8', errors='replace')
    raise ValueError('Must pass --sql-zip or --sql')


def build_zxdb_table(sql_zip=None, sql_path=None, include_aliases=True):
    """Parse ZXDB dump and return sorted rows + statistics."""
    entries = {}
    entry_tags = {}
    aliases = {}

    zf, stream = _open_sql_stream(sql_zip=sql_zip, sql_path=sql_path)
    try:
        table = None
        for line in stream:
            if line.startswith('INSERT INTO `'):
                table = line.split('`', 2)[1]
                continue
            if table in ('entries', 'members', 'aliases') and line.lstrip().startswith('('):
                row = parse_sql_tuple(line)
                if row:
                    if table == 'entries':
                        eid, title, _xrated, mach, _players, genre = row[:6]
                        entries[eid] = (title, mach, genre)
                    elif table == 'members':
                        tid, eid = row[0], row[1]
                        if tid in ZXDB_TAG_TO_PRESET:
                            entry_tags.setdefault(eid, set()).add(tid)
                    elif table == 'aliases' and include_aliases:
                        eid, _rel, _lang, title = row[:4]
                        aliases.setdefault(eid, []).append(title)
            if table is not None and line.rstrip().endswith(';'):
                table = None
    finally:
        stream.close()
        if zf is not None:
            zf.close()

    # Select best entry per normalized primary title.
    primary_map = {}
    for eid, tids in entry_tags.items():
        ent = entries.get(eid)
        if ent is None:
            continue
        title, mach, genre = ent
        if mach not in ZX_SPECTRUM_MACHINES:
            continue
        if genre is None or not (SOFTWARE_GENRE_MIN <= genre <= SOFTWARE_GENRE_MAX):
            continue
        picked = pick_presets(tids)
        if picked is None:
            continue
        norm = normalize_title(title)
        if not norm:
            continue
        is_game = 1 if genre <= GAME_GENRE_MAX else 0
        rank = (-is_game, -len(tids), eid)
        prev = primary_map.get(norm)
        if prev is None or rank < prev[0]:
            primary_map[norm] = (rank, picked[0], picked[1], eid, False)

    # Add aliases that do not collide with any primary title.
    alias_map = {}
    if include_aliases:
        for eid, tids in entry_tags.items():
            ent = entries.get(eid)
            if ent is None:
                continue
            _title, mach, genre = ent
            if mach not in ZX_SPECTRUM_MACHINES:
                continue
            if genre is None or not (SOFTWARE_GENRE_MIN <= genre <= SOFTWARE_GENRE_MAX):
                continue
            picked = pick_presets(tids)
            if picked is None:
                continue
            is_game = 1 if genre <= GAME_GENRE_MAX else 0
            rank = (-is_game, -len(tids), eid)
            for alt in aliases.get(eid, ()):
                norm = normalize_title(alt)
                if not norm or norm in primary_map:
                    continue
                prev = alias_map.get(norm)
                if prev is None or rank < prev[0]:
                    alias_map[norm] = (rank, picked[0], picked[1], eid, True)

    combined = {**primary_map, **alias_map}
    rows = [
        (norm, val[1], val[2], val[3], val[4])
        for norm, val in sorted(combined.items(), key=lambda kv: kv[0])
    ]
    return rows, len(entries), len(entry_tags)


def write_zxdb_tsv(out_path, rows):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = ['norm_title\tprimary_preset\tsecondary_preset\tzxdb_id']
    for norm, p1, p2, eid, _is_alias in rows:
        lines.append(f'{norm}\t{p1}\t{p2}\t{eid}')
    payload = '\n'.join(lines) + '\n'
    out_path.write_text(payload, encoding='utf-8', newline='\n')
    return len(payload.encode('utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--sql-zip', type=Path, help='Path to ZXDB_mysql.sql.zip')
    src.add_argument('--sql', type=Path, help='Path to extracted ZXDB_mysql.sql')
    parser.add_argument('--out-dir', type=Path, default=ROOT / 'assets/controls',
                        help='Output directory (default: assets/controls)')
    parser.add_argument('--no-aliases', action='store_true',
                        help='Do not include normalized alias rows from aliases table')
    args = parser.parse_args()

    rows, total_entries, tagged_entries = build_zxdb_table(
        sql_zip=args.sql_zip,
        sql_path=args.sql,
        include_aliases=not args.no_aliases,
    )
    tsv_path = args.out_dir / 'zxdb-controls.v1.tsv'
    tsv_bytes = write_zxdb_tsv(tsv_path, rows)

    primary_counts = Counter(PRESET_SCHEMES[r[1]][0] for r in rows)
    alias_rows = sum(1 for r in rows if r[4])
    summary = {
        'zxdbTotalEntries': total_entries,
        'zxdbTaggedEntries': tagged_entries,
        'tsvRows': len(rows),
        'primaryTitleRows': len(rows) - alias_rows,
        'aliasRows': alias_rows,
        'tsvBytes': tsv_bytes,
        'primaryPresetBreakdown': dict(sorted(primary_counts.items())),
        'outputPath': str(tsv_path),
    }
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
