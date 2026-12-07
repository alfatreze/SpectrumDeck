#!/usr/bin/env python3
"""Run Tier-A Z80 CPU verification suites (FUSE, ZEXDOC, ZEXALL) on T80pa via GHDL."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T80_DIR = ROOT / "src" / "fpga" / "core" / "T80"
SIM_DIR = ROOT / "tests" / "sim"
SUITE_DIR = ROOT / "build" / "cpu_suites"
WORK_DIR = SUITE_DIR / "ghdl_work"

T80_SOURCES = [
    T80_DIR / "T80_Pack.vhd",
    T80_DIR / "T80_Reg.vhd",
    T80_DIR / "T80_ALU.vhd",
    T80_DIR / "T80_MCode.vhd",
    T80_DIR / "T80.vhd",
    T80_DIR / "T80pa.vhd",
]

UPSTREAM_URLS = {
    "tests.in": [
        "https://sourceforge.net/p/fuse-emulator/fuse/ci/master/tree/z80/tests/tests.in?format=raw",
    ],
    "tests.expected": [
        "https://sourceforge.net/p/fuse-emulator/fuse/ci/master/tree/z80/tests/tests.expected?format=raw",
    ],
    "zexdoc.com": [
        "https://raw.githubusercontent.com/superzazu/z80/master/roms/zexdoc.com",
        "https://raw.githubusercontent.com/anotherlin/z80emu/master/testfiles/zexdoc.com",
    ],
    "zexall.com": [
        "https://raw.githubusercontent.com/superzazu/z80/master/roms/zexall.com",
        "https://raw.githubusercontent.com/anotherlin/z80emu/master/testfiles/zexall.com",
    ],
}

DOC_FLAG_MASK = 0xD7  # S(7), Z(6), H(4), P/V(2), N(1), C(0); excludes YF(5), XF(3)


def find_ghdl() -> Path:
    local_ghdl = ROOT / "build" / "tools" / "ghdl" / "bin" / "ghdl"
    if local_ghdl.is_file():
        return local_ghdl
    which_ghdl = shutil.which("ghdl")
    if which_ghdl:
        return Path(which_ghdl)
    raise FileNotFoundError(
        "ghdl not found in PATH or build/tools/ghdl/bin/ghdl"
    )


def fetch_suites(force: bool = False) -> None:
    SUITE_DIR.mkdir(parents=True, exist_ok=True)
    for filename, urls in UPSTREAM_URLS.items():
        dest = SUITE_DIR / filename
        if dest.is_file() and not force and dest.stat().st_size > 0:
            continue
        last_err: Exception | None = None
        for url in urls:
            try:
                print(f"[fetch] {filename} <- {url}")
                req = urllib.request.Request(url, headers={"User-Agent": "SpectrumDeck-CPU-Verifier/1.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                dest.write_bytes(data)
                break
            except Exception as exc:
                last_err = exc
        else:
            raise RuntimeError(f"Failed to fetch {filename}: {last_err}")

    # Validate fetched files
    for zex in ("zexdoc.com", "zexall.com"):
        sz = (SUITE_DIR / zex).stat().st_size
        if sz != 8704:
            raise RuntimeError(f"{zex} expected 8704 bytes, got {sz}")
    tin = (SUITE_DIR / "tests.in").read_text(encoding="ascii")
    texp = (SUITE_DIR / "tests.expected").read_text(encoding="ascii")
    if not tin.startswith("00\n") or not texp.startswith("00\n"):
        raise RuntimeError("Invalid FUSE tests.in or tests.expected header")
    print("[fetch] All Tier-A vectors validated in build/cpu_suites/")


def ghdl_compile(ghdl: Path, tb_path: Path, top_entity: str) -> Path:
    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    flags = ["--std=08", "-fsynopsys", "-O3", f"--workdir={WORK_DIR}"]
    for src in [*T80_SOURCES, tb_path]:
        subprocess.run([str(ghdl), "-a", *flags, str(src)], check=True, cwd=ROOT)
    subprocess.run(
        [str(ghdl), "-e", *flags, "-o", str(WORK_DIR / top_entity), top_entity],
        check=True,
        cwd=WORK_DIR,
    )
    return WORK_DIR / top_entity


def pack_dir_bits(
    af: int, bc: int, de: int, hl: int,
    afp: int, bcp: int, dep: int, hlp: int,
    ix: int, iy: int, sp: int, pc: int,
    i_reg: int, r_reg: int, iff1: int, iff2: int, im: int,
) -> str:
    """Pack 212-bit DIR vector matching T80.vhd / T80_Reg.vhd layout."""
    val = 0
    val |= ((af >> 8) & 0xFF) << 0       # A
    val |= (af & 0xFF) << 8              # F
    val |= ((afp >> 8) & 0xFF) << 16     # A'
    val |= (afp & 0xFF) << 24            # F'
    val |= (i_reg & 0xFF) << 32          # I
    val |= (r_reg & 0xFF) << 40          # R
    val |= (sp & 0xFFFF) << 48           # SP
    val |= (pc & 0xFFFF) << 64           # PC
    val |= (bc & 0xFFFF) << 80           # BC
    val |= (de & 0xFFFF) << 96           # DE
    val |= (hl & 0xFFFF) << 112          # HL
    val |= (ix & 0xFFFF) << 128          # IX
    val |= (bcp & 0xFFFF) << 144         # BC'
    val |= (dep & 0xFFFF) << 160         # DE'
    val |= (hlp & 0xFFFF) << 176         # HL'
    val |= (iy & 0xFFFF) << 192          # IY
    val |= (im & 0x3) << 208             # IM
    val |= (iff1 & 0x1) << 210           # IFF1
    val |= (iff2 & 0x1) << 211           # IFF2
    return f"{val:053x}"


def unpack_reg_bits(hex_str: str) -> dict[str, int]:
    val = int(hex_str, 16)
    a = (val >> 0) & 0xFF
    f = (val >> 8) & 0xFF
    ap = (val >> 16) & 0xFF
    fp = (val >> 24) & 0xFF
    return {
        "AF": (a << 8) | f,
        "A": a,
        "F": f,
        "AFp": (ap << 8) | fp,
        "I": (val >> 32) & 0xFF,
        "R": (val >> 40) & 0xFF,
        "SP": (val >> 48) & 0xFFFF,
        "PC": (val >> 64) & 0xFFFF,
        "BC": (val >> 80) & 0xFFFF,
        "DE": (val >> 96) & 0xFFFF,
        "HL": (val >> 112) & 0xFFFF,
        "IX": (val >> 128) & 0xFFFF,
        "BCp": (val >> 144) & 0xFFFF,
        "DEp": (val >> 160) & 0xFFFF,
        "HLp": (val >> 176) & 0xFFFF,
        "IY": (val >> 192) & 0xFFFF,
        "IM": (val >> 208) & 0x3,
        "IFF1": (val >> 210) & 0x1,
        "IFF2": (val >> 211) & 0x1,
    }


def parse_fuse_in(path: Path, max_tests: int | None) -> list[dict]:
    blocks = path.read_text(encoding="ascii").strip().split("\n\n")
    if max_tests is not None:
        blocks = blocks[:max_tests]
    tests = []
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        name = lines[0]
        regs = [int(x, 16) for x in lines[1].split()]
        # AF BC DE HL AF' BC' DE' HL' IX IY SP PC MEMPTR
        st = lines[2].split()
        i_reg = int(st[0], 16)
        r_reg = int(st[1], 16)
        iff1 = int(st[2])
        iff2 = int(st[3])
        im = int(st[4])
        tstates_limit = int(st[6])
        mem: list[tuple[int, int]] = []
        for ln in lines[3:]:
            parts = ln.split()
            if parts[0] == "-1":
                break
            addr = int(parts[0], 16)
            for tok in parts[1:]:
                if tok == "-1":
                    break
                mem.append((addr & 0xFFFF, int(tok, 16)))
                addr += 1
        tests.append({
            "name": name,
            "dir_hex": pack_dir_bits(
                regs[0], regs[1], regs[2], regs[3],
                regs[4], regs[5], regs[6], regs[7],
                regs[8], regs[9], regs[10], regs[11],
                i_reg, r_reg, iff1, iff2, im,
            ),
            "tstates_limit": tstates_limit,
            "mem": mem,
            "init_mem": {addr: val for addr, val in mem},
        })
    return tests


def parse_fuse_expected(path: Path, max_tests: int | None) -> dict[str, dict]:
    blocks = path.read_text(encoding="ascii").strip().split("\n\n")
    if max_tests is not None:
        blocks = blocks[:max_tests]
    expected: dict[str, dict] = {}
    for block in blocks:
        lines = [ln.rstrip() for ln in block.splitlines() if ln.strip()]
        name = lines[0].strip()
        idx = 1
        while idx < len(lines) and re.match(r"^\s*\d+\s+(MC|MR|MW|PR|PW|PC)\b", lines[idx]):
            idx += 1
        regs = [int(x, 16) for x in lines[idx].split()]
        st = lines[idx + 1].split()
        mem: dict[int, int] = {}
        for ln in lines[idx + 2:]:
            parts = ln.split()
            if parts[0] == "-1":
                break
            addr = int(parts[0], 16)
            for tok in parts[1:]:
                if tok == "-1":
                    break
                mem[addr & 0xFFFF] = int(tok, 16)
                addr += 1
        expected[name] = {
            "AF": regs[0], "BC": regs[1], "DE": regs[2], "HL": regs[3],
            "AFp": regs[4], "BCp": regs[5], "DEp": regs[6], "HLp": regs[7],
            "IX": regs[8], "IY": regs[9], "SP": regs[10], "PC": regs[11],
            "I": int(st[0], 16), "R": int(st[1], 16),
            "IFF1": int(st[2]), "IFF2": int(st[3]),
            "IM": int(st[4]), "halted": int(st[5]), "tstates": int(st[6]),
            "mem": mem,
        }
    return expected


def run_fuse(ghdl: Path, max_tests: int | None) -> int:
    tests = parse_fuse_in(SUITE_DIR / "tests.in", max_tests)
    expected_map = parse_fuse_expected(SUITE_DIR / "tests.expected", max_tests)

    vec_path = SUITE_DIR / "fuse_vectors.txt"
    out_path = SUITE_DIR / "fuse_results.txt"
    with vec_path.open("w", encoding="ascii") as f:
        for t in tests:
            f.write(f"{t['name']}\n")
            f.write(f"{t['dir_hex']} {t['tstates_limit']}\n")
            for addr, val in t["mem"]:
                f.write(f"{addr} {val}\n")
            f.write("-1\n")

    print(f"[fuse] Compiling T80pa + tb_t80pa_fuse ({len(tests)} tests)...")
    t0 = time.monotonic()
    ghdl_compile(ghdl, SIM_DIR / "tb_t80pa_fuse.vhd", "tb_t80pa_fuse")
    t1 = time.monotonic()
    print(f"[fuse] Running simulation...")
    subprocess.run(
        [
            str(ghdl), "-r", "--std=08", "-fsynopsys",
            f"--workdir={WORK_DIR}", "tb_t80pa_fuse",
            "--ieee-asserts=disable-at-0",
            f"-gVECTOR_FILE={vec_path}",
            f"-gOUTPUT_FILE={out_path}",
        ],
        check=True,
        cwd=WORK_DIR,
    )
    t2 = time.monotonic()

    # Parse simulator results
    init_mem_map = {t["name"]: t["init_mem"] for t in tests}
    raw_lines = [ln.strip() for ln in out_path.read_text(encoding="ascii").splitlines() if ln.strip()]
    idx = 0
    strict_pass = 0
    doc_pass = 0
    doc_fails: list[tuple[str, list[str]]] = []
    undoc_diffs: list[tuple[str, int, int]] = []

    while idx < len(raw_lines):
        name = raw_lines[idx]
        reg_hex, ts_str, halt_str = raw_lines[idx + 1].split()
        idx += 2
        got_mem: dict[int, int] = {}
        while idx < len(raw_lines):
            parts = raw_lines[idx].split()
            idx += 1
            if parts[0] == "-1":
                break
            got_mem[int(parts[0])] = int(parts[1])

        got = unpack_reg_bits(reg_hex)
        got["tstates"] = int(ts_str)
        got["halted"] = int(halt_str)
        got["mem"] = got_mem

        exp = expected_map[name]
        init_mem = init_mem_map[name]
        diffs_doc: list[str] = []
        undoc_flag_only = False

        for k in ("A", "BC", "DE", "HL", "AFp", "BCp", "DEp", "HLp", "IX", "IY", "SP", "PC", "I", "R", "IFF1", "IFF2", "IM", "halted", "tstates"):
            gk = got[k] if k != "A" else got["A"]
            ek = exp[k] if k != "A" else (exp["AF"] >> 8)
            if gk != ek:
                w = 4 if k in ("BC", "DE", "HL", "AFp", "BCp", "DEp", "HLp", "IX", "IY", "SP", "PC") else 2
                if k in ("IFF1", "IFF2", "IM", "halted", "tstates"):
                    diffs_doc.append(f"{k}: got {gk} != exp {ek}")
                else:
                    diffs_doc.append(f"{k}: got 0x{gk:0{w}x} != exp 0x{ek:0{w}x}")

        gf = got["F"]
        ef = exp["AF"] & 0xFF
        if (gf & DOC_FLAG_MASK) != (ef & DOC_FLAG_MASK):
            diffs_doc.append(f"F(doc): got 0x{gf:02x} != exp 0x{ef:02x}")
        elif gf != ef:
            undoc_flag_only = True
            undoc_diffs.append((name, gf, ef))

        # Compare final 64 KiB RAM state (init_mem overlaid by got_mem vs exp['mem'])
        mem_mismatches: list[str] = []
        for addr in sorted(set(got_mem.keys()) | set(exp["mem"].keys())):
            gv = got_mem.get(addr, init_mem.get(addr, 0))
            ev = exp["mem"].get(addr, init_mem.get(addr, 0))
            if gv != ev:
                mem_mismatches.append(f"0x{addr:04x}: got 0x{gv:02x} != exp 0x{ev:02x}")
        if mem_mismatches:
            diffs_doc.append("MEM: " + ", ".join(mem_mismatches))

        if not diffs_doc:
            doc_pass += 1
            if not undoc_flag_only:
                strict_pass += 1
        else:
            doc_fails.append((name, diffs_doc))

    total = len(tests)
    print(f"\n=== FUSE Z80 Suite Summary ({total} tests, compile={t1-t0:.2f}s, sim={t2-t1:.2f}s) ===")
    print(f"Documented pass (registers, documented flags S/Z/H/P/N/C, tstates, halted, RAM): {doc_pass}/{total} ({100.0*doc_pass/total:.2f}%)")
    print(f"Strict pass (including undocumented XF/YF bits 3,5 of F):                        {strict_pass}/{total} ({100.0*strict_pass/total:.2f}%)")
    print(f"Undocumented XF/YF-only differences:                                             {len(undoc_diffs)}/{total}")

    if undoc_diffs:
        print("\nXF/YF-only differences (first 20):")
        for name, gf, ef in undoc_diffs[:20]:
            print(f"  {name:12s}: got F=0x{gf:02x} vs exp F=0x{ef:02x} (xor=0x{gf^ef:02x})")
        if len(undoc_diffs) > 20:
            print(f"  ... ({len(undoc_diffs) - 20} more)")

    if doc_fails:
        print(f"\nNon-matching tests vs FUSE ({len(doc_fails)}), showing first 25:")
        for name, reasons in doc_fails[:25]:
            print(f"  DIFF {name}: " + "; ".join(reasons))
        return 1
    return 0


def run_zex(ghdl: Path, suite_name: str, max_tstates_m: int, progress_m: int) -> int:
    rom_path = SUITE_DIR / f"{suite_name}.com"
    print(f"\n[{suite_name}] Compiling T80pa + tb_t80pa_zex...")
    t0 = time.monotonic()
    ghdl_compile(ghdl, SIM_DIR / "tb_t80pa_zex.vhd", "tb_t80pa_zex")
    t1 = time.monotonic()
    print(f"[{suite_name}] Running {rom_path.name} (compile={t1-t0:.2f}s)...")

    cmd = [
        str(ghdl), "-r", "--std=08", "-fsynopsys",
        f"--workdir={WORK_DIR}", "tb_t80pa_zex",
        "--ieee-asserts=disable-at-0",
        f"-gROM_FILE={rom_path}",
        f"-gMAX_TSTATES_M={max_tstates_m}",
        f"-gPROGRESS_M={progress_m}",
    ]
    run_start = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        cwd=WORK_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    ok_count = 0
    err_count = 0
    last_tstates_m = 0
    timed_out = False
    assert proc.stdout is not None
    for line in proc.stdout:
        line_s = line.rstrip("\n")
        elapsed = time.monotonic() - run_start
        if line_s.startswith("[PROGRESS]"):
            m = re.search(r"tstates_m=(\d+)", line_s)
            if m:
                last_tstates_m = int(m.group(1))
                kt_s = (last_tstates_m * 1000.0) / max(elapsed, 1e-6)
                print(f"{line_s} elapsed={elapsed:.1f}s rate={kt_s:.2f}k_T/s", flush=True)
                continue
        if line_s.startswith("[ZEX_DONE]"):
            m = re.search(r"tstates_m=(\d+)", line_s)
            if m:
                last_tstates_m = int(m.group(1))
        if line_s.startswith("[ZEX_TIMEOUT]"):
            timed_out = True
        if "  OK" in line_s or line_s.endswith("OK"):
            ok_count += 1
        elif "ERROR" in line_s:
            err_count += 1
        print(line_s, flush=True)

    rc = proc.wait()
    elapsed = time.monotonic() - run_start
    kt_s = (last_tstates_m * 1000.0) / max(elapsed, 1e-6)
    eta_hours = (46700.0 / max(last_tstates_m / max(elapsed, 1e-6), 1e-9)) / 3600.0 if last_tstates_m > 0 else 0.0
    print(
        f"\n=== {suite_name.upper()} Summary ===\n"
        f"Groups OK={ok_count}, ERROR={err_count}, elapsed={elapsed:.1f}s, "
        f"simulated={last_tstates_m}M T-states ({kt_s:.2f} kT/s), "
        f"est_full_46.7B_ETA={eta_hours:.1f}h, exit={rc}, cap_hit={timed_out}"
    )
    return 1 if (rc != 0 or err_count > 0) else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Tier-A Z80 CPU suites on T80pa via GHDL")
    parser.add_argument("--suite", choices=["fuse", "zexdoc", "zexall", "all"], default="fuse")
    parser.add_argument("--max-tests", type=int, default=None, help="Limit number of FUSE tests")
    parser.add_argument("--fetch-only", action="store_true", help="Only download/validate test suites")
    parser.add_argument("--max-tstates-m", type=int, default=0, help="Stop ZEX after N million T-states (0=unlimited)")
    parser.add_argument("--progress-m", type=int, default=100, help="Print ZEX progress every N million T-states")
    args = parser.parse_args()

    fetch_suites(force=False)
    if args.fetch_only:
        return 0

    ghdl = find_ghdl()
    ver_out = subprocess.check_output([str(ghdl), "--version"], text=True).splitlines()[0]
    print(f"[ghdl] {ghdl} ({ver_out})")

    rc = 0
    if args.suite in ("fuse", "all"):
        rc |= run_fuse(ghdl, args.max_tests)
    if args.suite in ("zexdoc", "all"):
        rc |= run_zex(ghdl, "zexdoc", args.max_tstates_m, args.progress_m)
    if args.suite in ("zexall", "all"):
        rc |= run_zex(ghdl, "zexall", args.max_tstates_m, args.progress_m)
    return rc


if __name__ == "__main__":
    sys.exit(main())
