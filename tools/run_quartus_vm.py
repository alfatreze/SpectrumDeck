#!/usr/bin/env python3
"""Run clean M0 Quartus Prime Lite 25.1 map/fit jobs on the build VM and apply local structural gates."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SSH_HOST = "taualpha@127.0.0.1"
SSH_PORT = "2222"
SSH_KEY = "/Users/abel.santos/.ssh/taualpha_vm_ed25519"
QUARTUS_BIN = "/home/taualpha/intelFPGA_lite/25.1std/quartus/bin"
MIN_FREE_KB = 2 * 1024 * 1024  # > 2 GiB free in /tmp
REV_TABLE = bytes(int(f"{v:08b}"[::-1], 2) for v in range(256))

STA_POSTMAP_FORBIDDEN_RE = re.compile(
    r"(Warning\s*\((?:332174|332049|332060|332043)\)|Ignored filter|could not be matched|ERROR:|Error:)",
    re.IGNORECASE,
)


def ssh_base() -> list[str]:
    return [
        "ssh", "-i", SSH_KEY, "-p", SSH_PORT,
        "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", SSH_HOST,
    ]


def run_ssh(cmd: str, check: bool = True, timeout: int = 7200) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*ssh_base(), cmd],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=check,
    )


def scp_to_vm(local_path: Path, remote_path: str) -> None:
    subprocess.run(
        [
            "scp", "-i", SSH_KEY, "-P", SSH_PORT,
            "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
            str(local_path), f"{SSH_HOST}:{remote_path}",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )


def scp_from_vm(remote_path: str, local_path: Path) -> None:
    local_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "scp", "-i", SSH_KEY, "-P", SSH_PORT,
            "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
            f"{SSH_HOST}:{remote_path}", str(local_path),
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )


def vm_preflight(allow_concurrent: bool = False) -> None:
    probe = run_ssh(
        "df -Pk /tmp | tail -n 1 && pgrep -af 'quartus_(map|fit|sta|asm|cdb|sh|stp)' || true",
        timeout=30,
    )
    lines = [l.strip() for l in probe.stdout.splitlines() if l.strip()]
    if not lines:
        raise RuntimeError("VM /tmp disk probe returned empty output")
    cols = lines[0].split()
    avail_kb = int(cols[3])
    if avail_kb < MIN_FREE_KB:
        raise RuntimeError(f"Insufficient free space in VM /tmp: {avail_kb // 1024} MiB < 2048 MiB")
    active = [l for l in lines[1:] if "pgrep" not in l]
    if active and not allow_concurrent:
        raise RuntimeError(f"Active Quartus process already running on VM: {active}")


def stage_to_vm(stage: str) -> tuple[str, dict]:
    subprocess.run([sys.executable, str(ROOT / "tools" / "export_quartus_input.py")], cwd=ROOT, check=True)
    manifest = json.loads((ROOT / "build" / "quartus-input-manifest.json").read_text())
    tarball = ROOT / "build" / "quartus-input.tar.gz"

    ts = time.strftime("%Y%m%d-%H%M%S")
    remote_dir = f"/tmp/spectrumdeck-m0-{stage}-{ts}"
    remote_tar = f"{remote_dir}/quartus-input.tar.gz"
    run_ssh(f"mkdir -p '{remote_dir}'", timeout=30)
    scp_to_vm(tarball, remote_tar)

    key_files = [
        "src/fpga/core/core_top.sv",
        "src/fpga/core/core_constraints.sdc",
        "src/fpga/ap_core.qsf",
        "src/firmware/firmware.hex",
    ]
    checks = manifest["sourceSHA256"]
    expected_lines = " ".join(f"'{checks[k]}  {k}'" for k in key_files)
    verify_cmd = (
        f"cd '{remote_dir}' && tar -xzf quartus-input.tar.gz && rm -f quartus-input.tar.gz && "
        f"printf '%s\\n' {expected_lines} | sha256sum -c -"
    )
    res = run_ssh(verify_cmd, check=False, timeout=120)
    if res.returncode != 0:
        raise RuntimeError(f"Remote staging / SHA-256 verification failed:\n{res.stdout}\n{res.stderr}")
    return remote_dir, manifest


def summarize_four_corners(sta_path: Path) -> tuple[list[str], str]:
    txt = sta_path.read_text(errors="replace")
    corners: list[str] = []
    for title in (
        "Slow 1100mV 85C Model Setup Summary",
        "Slow 1100mV 85C Model Hold Summary",
        "Slow 1100mV 85C Model Recovery Summary",
        "Slow 1100mV 85C Model Removal Summary",
        "Slow 1100mV 0C Model Setup Summary",
        "Slow 1100mV 0C Model Hold Summary",
        "Slow 1100mV 0C Model Recovery Summary",
        "Slow 1100mV 0C Model Removal Summary",
        "Fast 1100mV 85C Model Setup Summary",
        "Fast 1100mV 85C Model Hold Summary",
        "Fast 1100mV 85C Model Recovery Summary",
        "Fast 1100mV 85C Model Removal Summary",
        "Fast 1100mV 0C Model Setup Summary",
        "Fast 1100mV 0C Model Hold Summary",
        "Fast 1100mV 0C Model Recovery Summary",
        "Fast 1100mV 0C Model Removal Summary",
    ):
        m = re.search(
            rf";\s+{re.escape(title)}\s+;.*?\n\+[-+]+\+\n;[^\n]+\n\+[-+]+\+\n(.*?)\n\+[-+]+\+",
            txt,
            re.DOTALL,
        )
        if not m:
            continue
        worst = None
        worst_clk = ""
        for row in m.group(1).splitlines():
            if not row.startswith(";"):
                continue
            cells = [c.strip() for c in row.strip(";").split(";")]
            if len(cells) >= 2:
                try:
                    slack = float(cells[1])
                except ValueError:
                    continue
                if worst is None or slack < worst:
                    worst = slack
                    worst_clk = cells[0]
        if worst is not None:
            corners.append(f"{title.replace(' Model ', ' ').replace(' Summary', '')}: {worst:+.3f} ns ({worst_clk})")
    return corners, txt


def run_map(remote_dir: str | None, allow_concurrent: bool = False, revision: str = "ap_core") -> int:
    vm_preflight(allow_concurrent=allow_concurrent)
    rdir = remote_dir or stage_to_vm("map")[0]
    out_tag = "quartus-m0-map" if revision == "ap_core" else f"quartus-{revision}-map"
    out_dir = ROOT / "build" / out_tag
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = (
        f"cd '{rdir}/src/fpga' && "
        f"{QUARTUS_BIN}/quartus_sh -t apf/build_id_gen.tcl && "
        f"{QUARTUS_BIN}/quartus_map --read_settings_files=on --write_settings_files=off -c {revision} ap_core && "
        f"'{QUARTUS_BIN}/quartus_sta' -t ../../tools/check_post_map_sdc.tcl {revision} > output_files/post_map_sta.log 2>&1"
    )
    res = run_ssh(cmd, check=False, timeout=3600)
    (out_dir / "vm_map_run.log").write_text(res.stdout + "\n" + res.stderr)

    for fname in (
        f"{revision}.map.rpt",
        "post_map_sta.log",
        "post_map_clocks.rpt",
        "post_map_check_timing.rpt",
        "post_map_sdc.rpt",
    ):
        try:
            scp_from_vm(f"{rdir}/src/fpga/output_files/{fname}", out_dir / fname)
        except subprocess.CalledProcessError:
            if fname in (f"{revision}.map.rpt", "post_map_sta.log"):
                print(f"FAIL: missing {fname}; see {out_dir / 'vm_map_run.log'}")
                return 1

    if res.returncode != 0:
        print(f"FAIL: quartus_map/post_map_sta failed (rc={res.returncode}); remote_dir={rdir}")
        return 1

    sta_log = (out_dir / "post_map_sta.log").read_text(errors="replace")
    sta_bad = [
        line.strip()
        for line in sta_log.splitlines()
        if "Warning (332054)" not in line and STA_POSTMAP_FORBIDDEN_RE.search(line)
    ]
    if sta_bad:
        print("FAIL: post_map_sta structural/SDC warnings:")
        for b in sta_bad:
            print(f"  - {b}")
        print(f"remote_dir={rdir}")
        return 1

    gate = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_map_gate.py"), "--map", str(out_dir / f"{revision}.map.rpt"), "--profile", "core"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    print(gate.stdout.strip())
    if gate.returncode != 0:
        print(f"remote_dir={rdir}")
        return gate.returncode

    if revision == "ap_core_jtag":
        map_txt = (out_dir / f"{revision}.map.rpt").read_text(errors="replace")
        if "sd_jtag_debug" not in map_txt or "sld_virtual_jtag" not in map_txt:
            print(f"FAIL: {revision}.map.rpt does not instantiate sd_jtag_debug / sld_virtual_jtag!")
            print(f"remote_dir={rdir}")
            return 1

    print(f"OK: map stage passed (rev={revision}); remote_dir={rdir}")
    return 0


def run_fit(remote_dir: str | None, keep_remote: bool, allow_concurrent: bool = False, revision: str = "ap_core") -> int:
    vm_preflight(allow_concurrent=allow_concurrent)
    fresh = remote_dir is None
    rdir = remote_dir or stage_to_vm("fit")[0]
    out_tag = "quartus-m0-fit" if revision == "ap_core" else f"quartus-{revision}-fit"
    out_dir = ROOT / "build" / out_tag
    out_dir.mkdir(parents=True, exist_ok=True)

    prep_steps = (
        f"{QUARTUS_BIN}/quartus_sh -t apf/build_id_gen.tcl && "
        f"{QUARTUS_BIN}/quartus_map --read_settings_files=on --write_settings_files=off -c {revision} ap_core && "
        if fresh
        else ""
    )
    cmd = (
        f"cd '{rdir}/src/fpga' && {prep_steps}"
        f"{QUARTUS_BIN}/quartus_fit --read_settings_files=on --write_settings_files=off -c {revision} ap_core && "
        f"{QUARTUS_BIN}/quartus_sta --multicorner=on -c {revision} ap_core && "
        f"{QUARTUS_BIN}/quartus_sta -t ../../tools/report_fit_timing.tcl {revision} > output_files/fit_report_timing.log 2>&1 && "
        f"{QUARTUS_BIN}/quartus_asm --read_settings_files=on --write_settings_files=off -c {revision} ap_core"
    )
    res = run_ssh(cmd, check=False, timeout=14400)
    (out_dir / "vm_fit_run.log").write_text(res.stdout + "\n" + res.stderr)

    for fname in (
        f"{revision}.map.rpt",
        f"{revision}.fit.rpt",
        f"{revision}.sta.rpt",
        f"{revision}.asm.rpt",
        f"{revision}.rbf",
        f"{revision}.sof",
        "fit_worst_setup_85c.rpt",
        "fit_worst_setup_0c.rpt",
        "fit_worst_setup_clksys_85c.rpt",
        "fit_worst_setup_clksys_0c.rpt",
        "fit_worst_recovery.rpt",
        "fit_report_timing.log",
    ):
        try:
            scp_from_vm(f"{rdir}/src/fpga/output_files/{fname}", out_dir / fname)
        except subprocess.CalledProcessError:
            pass

    if not keep_remote:
        run_ssh(f"rm -rf '{rdir}'", check=False, timeout=60)

    if res.returncode != 0:
        print(f"FAIL: quartus fit/sta/asm failed (rc={res.returncode}); see {out_dir / 'vm_fit_run.log'}")
        return 1

    rbf_path = out_dir / f"{revision}.rbf"
    sof_path = out_dir / f"{revision}.sof"
    if not rbf_path.is_file():
        print(f"FAIL: missing {rbf_path}")
        return 1
    rev_path = ROOT / "build" / ("core.rbf_r" if revision == "ap_core" else f"{revision}.rbf_r")
    rev_bytes = rbf_path.read_bytes().translate(REV_TABLE)
    rev_path.write_bytes(rev_bytes)
    rbf_sha = hashlib.sha256(rev_bytes).hexdigest()

    gate = subprocess.run(
        [
            sys.executable, str(ROOT / "tools" / "check_map_gate.py"),
            "--map", str(out_dir / f"{revision}.map.rpt"),
            "--sta", str(out_dir / f"{revision}.sta.rpt"),
            "--profile", "core",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    print(gate.stdout.strip())
    if gate.returncode != 0:
        return gate.returncode

    corners, _ = summarize_four_corners(out_dir / f"{revision}.sta.rpt")
    for c in corners:
        print(f"CORNER: {c}")

    fit_txt = (out_dir / f"{revision}.fit.rpt").read_text(errors="replace")
    for pat in ("Logic utilization (in ALMs)", "Total block memory bits", "Total RAM Blocks", "Total DSP Blocks"):
        m = re.search(rf";\s*{re.escape(pat)}\s*;\s*([^;]+);", fit_txt)
        if m:
            print(f"FIT: {pat} = {m.group(1).strip()}")

    sof_note = f" sof={sof_path.relative_to(ROOT)} ({sof_path.stat().st_size} B)" if sof_path.is_file() else ""
    print(f"PACKAGE: {rev_path.relative_to(ROOT)} bytes={len(rev_bytes)} sha256={rbf_sha}{sof_note}")
    return 0


def run_update_mif(remote_dir: str | None, allow_concurrent: bool = False) -> int:
    if not remote_dir:
        raise ValueError("--remote-dir is required for --stage update-mif")
    vm_preflight(allow_concurrent=allow_concurrent)
    out_dir = ROOT / "build" / "quartus-m0-fit"
    out_dir.mkdir(parents=True, exist_ok=True)

    hex_path = ROOT / "src" / "firmware" / "firmware.hex"
    words = [int(tok, 16) for tok in hex_path.read_text().split()]
    if len(words) not in (8192, 16384):
        raise RuntimeError(f"Expected 8192 or 16384 32-bit words in {hex_path}, got {len(words)}")
    depth = len(words)

    orig_mif = out_dir / "orig_sprom.mif"
    scp_from_vm(f"{remote_dir}/src/fpga/db/ap_core.ram0_sprom_c26f30bf.hdl.mif", orig_mif)
    orig_txt = orig_mif.read_text(errors="replace")
    marker = "CONTENT BEGIN"
    idx = orig_txt.find(marker)
    if idx < 0:
        raise RuntimeError("Missing CONTENT BEGIN header in remote MIF")
    header = orig_txt[: idx + len(marker)] + "\n"

    updated_mif = out_dir / "updated_sprom.mif"
    with updated_mif.open("w") as f:
        f.write(header)
        for addr in range(depth - 1, -1, -1):
            f.write(f"\t{addr} :\t{words[addr]:032b};\n")
        f.write("END;\n")

    rbf_path = out_dir / "ap_core.rbf"
    prev_raw_sha = hashlib.sha256(rbf_path.read_bytes()).hexdigest() if rbf_path.is_file() else ""

    scp_to_vm(hex_path, f"{remote_dir}/src/firmware/firmware.hex")
    scp_to_vm(updated_mif, f"{remote_dir}/src/fpga/db/ap_core.ram0_sprom_c26f30bf.hdl.mif")

    cmd = (
        f"cd '{remote_dir}/src/fpga' && "
        f"{QUARTUS_BIN}/quartus_cdb ap_core --update_mif && "
        f"{QUARTUS_BIN}/quartus_asm --read_settings_files=on --write_settings_files=off ap_core"
    )
    res = run_ssh(cmd, check=False, timeout=1200)
    log_text = res.stdout + "\n" + res.stderr
    (out_dir / "vm_update_mif.log").write_text(log_text)
    if res.returncode != 0:
        print(f"FAIL: quartus_cdb --update_mif / quartus_asm failed (rc={res.returncode})")
        return 1
    if "ap_core.ram0_sprom_c26f30bf.hdl.mif" not in log_text:
        print("FAIL: quartus_cdb --update_mif did not report updating ap_core.ram0_sprom_c26f30bf.hdl.mif")
        return 1

    scp_from_vm(f"{remote_dir}/src/fpga/output_files/ap_core.rbf", rbf_path)
    scp_from_vm(f"{remote_dir}/src/fpga/output_files/ap_core.asm.rpt", out_dir / "ap_core.asm.rpt")

    raw_bytes = rbf_path.read_bytes()
    new_raw_sha = hashlib.sha256(raw_bytes).hexdigest()
    if prev_raw_sha and new_raw_sha == prev_raw_sha:
        print(f"FAIL: ap_core.rbf unchanged after --update_mif ({new_raw_sha})")
        return 1

    rev_path = ROOT / "build" / "core.rbf_r"
    rev_bytes = raw_bytes.translate(REV_TABLE)
    rev_path.write_bytes(rev_bytes)
    rev_sha = hashlib.sha256(rev_bytes).hexdigest()
    print(f"OK: update-mif complete; raw_sha256={new_raw_sha} rbf_r_sha256={rev_sha} bytes={len(rev_bytes)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["map", "fit", "update-mif"], required=True)
    ap.add_argument("--remote-dir", help="Reuse an existing prepared VM directory (e.g. from --stage map)")
    ap.add_argument("--keep-remote", action="store_true", help="Keep VM scratch dir after --stage fit completes")
    ap.add_argument("--allow-concurrent", action="store_true", help="Allow running alongside another active Quartus VM process")
    ap.add_argument("--revision", default="ap_core", help="Quartus revision to build (e.g. ap_core or ap_core_jtag)")
    args = ap.parse_args(argv)
    try:
        if args.stage == "map":
            return run_map(args.remote_dir, allow_concurrent=args.allow_concurrent, revision=args.revision)
        if args.stage == "update-mif":
            return run_update_mif(args.remote_dir, allow_concurrent=args.allow_concurrent)
        return run_fit(args.remote_dir, keep_remote=args.keep_remote, allow_concurrent=args.allow_concurrent, revision=args.revision)
    except Exception as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
