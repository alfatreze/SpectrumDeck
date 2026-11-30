#!/usr/bin/env python3
"""Structural-only Quartus Prime Lite .map.rpt / .sta.rpt gate (ADR-005).

Gates synthesis/STA outputs on structural invariants rather than unplaced
map timing noise:
  - Fatal synthesis errors (e.g. Error 10028, 12152, 125093)
  - CDC ALTSHIFT_TAPS inference (KB-010)
  - Required M10K/block RAM inferences and uninferred RAM diff vs. baseline
  - Cyclone V 5CEBA4F23C8 resource budget & I/O pin count
  - STA SDC structural health (ignored filters, unconstrained/overwritten clocks)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LIMIT_ALMS = 18480
LIMIT_BLOCK_MEM_BITS = 3153920
LIMIT_MLAB_BITS = 193920
LIMIT_DSP_BLOCKS = 66
CORE_IO_PINS = 224

CDC_SHIFT_RE = re.compile(
    r"(synch_3|cdc_|release_pipe|reset_release|request_sync|acknowledge_sync|overflow_sync)",
    re.IGNORECASE,
)
FATAL_ERROR_RE = re.compile(r"^\s*Error\s*\(\d+\):", re.MULTILINE)
ALTSHIFT_INFO_RE = re.compile(
    r'^\s*Info\s*\(276034\):\s*Inferred altshift_taps megafunction from the following design logic:\s*"([^"]+)"',
    re.MULTILINE,
)
UNINFERRED_RAM_RE = re.compile(
    r'^\s*Info\s*\((?:276007|276004)\):\s*RAM logic\s*"([^"]+)"\s*is uninferred',
    re.MULTILINE,
)
STA_FORBIDDEN_RE = re.compile(
    r"(Warning\s*\((?:332174|332049|332060|332043)\)|Ignored filter|could not be matched)",
    re.IGNORECASE,
)


def parse_quartus_table(text: str, title: str) -> list[list[str]] | None:
    """Extract data rows from a named Quartus ASCII report table."""
    lines = text.splitlines()
    title_re = re.compile(rf"^;\s+{re.escape(title)}\s+;$")
    start_idx = None
    for idx, line in enumerate(lines):
        if title_re.match(line):
            # Skip TOC entries like `    8. Analysis & Synthesis RAM Summary`
            if idx + 1 < len(lines) and lines[idx + 1].startswith("+---"):
                start_idx = idx
                break
    if start_idx is None:
        return None

    rows: list[list[str]] = []
    borders_seen = 0
    for line in lines[start_idx + 1 :]:
        if line.startswith("+---"):
            borders_seen += 1
            if borders_seen >= 3:
                break
            continue
        if borders_seen == 2 and line.startswith(";"):
            cells = [c.strip() for c in line.strip(";").split(";")]
            rows.append(cells)
    return rows


def parse_int_cell(raw: str) -> int:
    cleaned = raw.replace(",", "").strip()
    return int(cleaned.split()[0])


def check_map_report(
    map_text: str,
    profile: str,
    require_rams: list[str],
    baseline_uninferred: set[str] | None,
) -> tuple[list[str], dict]:
    errors: list[str] = []

    fatal_hits = [line.strip() for line in map_text.splitlines() if FATAL_ERROR_RE.match(line)]
    for hit in fatal_hits:
        errors.append(f"fatal synthesis error: {hit}")

    for inst in ALTSHIFT_INFO_RE.findall(map_text):
        if CDC_SHIFT_RE.search(inst):
            errors.append(f"KB-010 CDC ALTSHIFT_TAPS inferred on synchronizer/CDC path: {inst}")

    ram_rows = parse_quartus_table(map_text, "Analysis & Synthesis RAM Summary")
    if ram_rows is None:
        errors.append("missing 'Analysis & Synthesis RAM Summary' table")
        inferred_names: list[str] = []
    else:
        inferred_names = [row[0] for row in ram_rows if row and row[0]]
        for req in require_rams:
            if not any(req in name for name in inferred_names):
                errors.append(f"required RAM '{req}' missing from inferred RAM summary")

    uninferred_nodes = UNINFERRED_RAM_RE.findall(map_text)
    if baseline_uninferred is not None:
        unexpected = sorted(set(uninferred_nodes) - baseline_uninferred)
        for node in unexpected:
            errors.append(f"new uninferred RAM node not in baseline allowlist: {node}")

    res_rows = parse_quartus_table(map_text, "Analysis & Synthesis Resource Usage Summary")
    metrics: dict[str, int] = {}
    if res_rows is None:
        errors.append("missing 'Analysis & Synthesis Resource Usage Summary' table")
    else:
        res_map = {row[0]: row[1] for row in res_rows if len(row) >= 2 and row[0] and row[1]}
        checks = [
            ("Estimate of Logic utilization (ALMs needed)", "alms", LIMIT_ALMS, "<="),
            ("Total block memory bits", "block_mem_bits", LIMIT_BLOCK_MEM_BITS, "<="),
            ("Total MLAB memory bits", "mlab_bits", LIMIT_MLAB_BITS, "<="),
            ("Total DSP Blocks", "dsp_blocks", LIMIT_DSP_BLOCKS, "<="),
        ]
        for label, key, limit, _ in checks:
            if label not in res_map:
                errors.append(f"missing resource row '{label}'")
                continue
            val = parse_int_cell(res_map[label])
            metrics[key] = val
            if val > limit:
                errors.append(f"Cyclone V budget exceeded for '{label}': {val} > {limit}")

        if "I/O pins" not in res_map:
            errors.append("missing resource row 'I/O pins'")
        else:
            pins = parse_int_cell(res_map["I/O pins"])
            metrics["io_pins"] = pins
            if profile == "core" and pins != CORE_IO_PINS:
                errors.append(f"core I/O pin count mismatch: {pins} != {CORE_IO_PINS}")

    metrics["inferred_rams"] = len(inferred_names)
    metrics["uninferred_rams"] = len(uninferred_nodes)
    return errors, metrics


def check_sta_report(sta_text: str) -> tuple[list[str], dict]:
    errors: list[str] = []
    clocks_checked = 0

    for line in sta_text.splitlines():
        if "Warning (332054)" in line:
            continue
        if STA_FORBIDDEN_RE.search(line):
            errors.append(f"STA structural violation: {line.strip()}")

    clk_rows = parse_quartus_table(sta_text, "Clock Status Summary")
    if clk_rows is None:
        errors.append("missing 'Clock Status Summary' table in STA report")
    else:
        for row in clk_rows:
            if len(row) < 4 or not row[0]:
                continue
            clocks_checked += 1
            if row[3].strip() != "Constrained":
                errors.append(f"unconstrained clock in Clock Status Summary: {row[0]} ({row[3]})")

    unconstrained_rows = parse_quartus_table(sta_text, "Unconstrained Paths Summary")
    if unconstrained_rows is None:
        errors.append("missing 'Unconstrained Paths Summary' table in STA report")
    else:
        by_prop = {row[0]: row[1:] for row in unconstrained_rows if len(row) >= 3 and row[0]}
        if "Unconstrained Clocks" not in by_prop:
            errors.append("missing 'Unconstrained Clocks' row in Unconstrained Paths Summary")
        else:
            setup_uc = parse_int_cell(by_prop["Unconstrained Clocks"][0])
            hold_uc = parse_int_cell(by_prop["Unconstrained Clocks"][1])
            if setup_uc > 0 or hold_uc > 0:
                errors.append(f"unconstrained clocks reported: setup={setup_uc}, hold={hold_uc}")

    return errors, {"clocks": clocks_checked}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--map", required=True, help="Path to Quartus .map.rpt")
    ap.add_argument("--sta", help="Optional path to Quartus .sta.rpt")
    ap.add_argument("--profile", choices=["core", "diagnostic"], default="core")
    ap.add_argument("--require-ram", action="append", default=[], help="Required RAM name substring")
    ap.add_argument("--baseline-uninferred", help="JSON file listing allowed uninferred RAM node names")
    args = ap.parse_args(argv)

    map_path = Path(args.map)
    if not map_path.is_file():
        print(f"FAIL: missing map report {map_path}")
        return 1

    require_rams = list(args.require_ram)
    if not require_rams and args.profile == "core":
        require_rams = ["pico_rom", "pico_ram", "bridgeram"]

    baseline_set: set[str] | None = None
    if args.baseline_uninferred:
        data = json.loads(Path(args.baseline_uninferred).read_text())
        if not isinstance(data, list) or not all(isinstance(x, str) for x in data):
            print("FAIL: --baseline-uninferred JSON must be a list of strings")
            return 1
        baseline_set = set(data)

    errors, metrics = check_map_report(
        map_path.read_text(errors="replace"),
        profile=args.profile,
        require_rams=require_rams,
        baseline_uninferred=baseline_set,
    )

    sta_info = ""
    if args.sta:
        sta_path = Path(args.sta)
        if not sta_path.is_file():
            errors.append(f"missing STA report {sta_path}")
        else:
            sta_errs, sta_metrics = check_sta_report(sta_path.read_text(errors="replace"))
            errors.extend(sta_errs)
            sta_info = f" clocks={sta_metrics['clocks']}"

    if errors:
        print(f"FAIL: map-gate ({len(errors)} violation(s))")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(
        f"OK: map-gate profile={args.profile} alms={metrics.get('alms', '?')} "
        f"mem_bits={metrics.get('block_mem_bits', '?')} mlab_bits={metrics.get('mlab_bits', '?')} "
        f"dsp={metrics.get('dsp_blocks', '?')} pins={metrics.get('io_pins', '?')} "
        f"rams={metrics['inferred_rams']}{sta_info}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
