#!/usr/bin/env python3
"""Safely install an openFPGA SpectrumDeck core onto an Analogue Pocket SD card.

Follows Tau Alpha's CARD_INSTALL_PROCEDURE.md contract:
  1. Pre-flight validate local package (check_pocket_json.py + bitstream presence)
  2. Back up any replaced card files + 5 /System/*_cache.bin files & SHA-256 verify
  3. Copy core JSONs, bitstream, icon, platform JSON/image, boot.rom & sample media
  4. SHA-256 verify every copied file on the card & validate card core folder
  5. Clear the 5 Pocket catalog caches (KB-056) & clean scoped AppleDouble junk
  6. Safely eject the card with diskutil (macOS)

Dry-run by default; pass --yes to write.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_CACHES = (
    "core_viewby_platform.bin",
    "corelist_cache.bin",
    "cores_cache.bin",
    "platform_viewby_category.bin",
    "platforms_cache.bin",
)
SKIP_NAMES = {".DS_Store", "deleteme.txt"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def should_skip(name: str) -> bool:
    return name.startswith("._") or name in SKIP_NAMES


def copy_and_verify(src: Path, dst: Path) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    src_sha = sha256_file(src)
    dst_sha = sha256_file(dst)
    if src_sha != dst_sha:
        raise RuntimeError(f"SHA-256 mismatch copying {src} -> {dst}: {src_sha} != {dst_sha}")
    return dst_sha


def clean_scoped_junk(paths: list[Path]) -> int:
    removed = 0
    for p in paths:
        if p.is_dir():
            for child in list(p.iterdir()):
                if child.name == ".DS_Store" or child.name.startswith("._"):
                    child.unlink()
                    removed += 1
        elif p.is_file() and (p.name == ".DS_Store" or p.name.startswith("._")):
            p.unlink()
            removed += 1
    return removed


def gather_copy_ops(
    card: Path,
    core_name: str,
    platform: str,
    carry_platform: str,
    carry_rom_core: str,
) -> tuple[list[tuple[Path, Path]], list[Path]]:
    local_core = ROOT / "dist" / "Cores" / core_name
    local_plat_json = ROOT / "dist" / "Platforms" / f"{platform}.json"
    local_plat_img = ROOT / "dist" / "Platforms" / "_images" / f"{platform}.bin"

    ops: list[tuple[Path, Path]] = []
    for item in sorted(local_core.iterdir()):
        if item.is_file() and not should_skip(item.name):
            ops.append((item, card / "Cores" / core_name / item.name))

    ops.append((ROOT / "LICENSE", card / "Cores" / core_name / "LICENSE"))
    ops.append((ROOT / "NOTICE.md", card / "Cores" / core_name / "NOTICE.md"))
    licenses_dir = ROOT / "LICENSES"
    if licenses_dir.is_dir():
        for lic_file in sorted(licenses_dir.iterdir()):
            if lic_file.is_file() and not lic_file.name.startswith(".") and not should_skip(lic_file.name):
                ops.append((lic_file, card / "Cores" / core_name / "LICENSES" / lic_file.name))

    ops.append((local_plat_json, card / "Platforms" / f"{platform}.json"))
    ops.append((local_plat_img, card / "Platforms" / "_images" / f"{platform}.bin"))

    local_assets_core = ROOT / "dist" / "Assets" / platform / core_name
    for fname in (
        "tamzen-12-regular.bin",
        "tamzen-12-bold.bin",
        "tamzen-14-bold.bin",
        "tamzen-20-bold.bin",
        "Tamzen-LICENSE.txt",
        "splash.bin",
    ):
        src_asset = local_assets_core / fname
        if src_asset.is_file():
            ops.append((src_asset, card / "Assets" / platform / core_name / fname))

    carry_rom = card / "Assets" / carry_platform / carry_rom_core / "boot.rom"
    if carry_rom.is_file():
        ops.append((carry_rom, card / "Assets" / platform / core_name / "boot.rom"))

    carry_common = card / "Assets" / carry_platform / "common"
    if carry_common.is_dir():
        for media in sorted(carry_common.iterdir()):
            if media.is_file() and not should_skip(media.name):
                ops.append((media, card / "Assets" / platform / "common" / media.name))

    touched_dirs = [
        card / "Cores" / core_name,
        card / "Cores" / core_name / "LICENSES",
        card / "Cores" / f"._{core_name}",
        card / "Platforms" / f"._{platform}.json",
        card / "Platforms" / "_images" / f"._{platform}.bin",
        card / "Assets" / platform / core_name,
        card / "Assets" / platform / "common",
        card / "Assets" / platform,
    ]
    return ops, touched_dirs


def backup_and_verify(card: Path, backup_dir: Path, core_name: str, platform: str) -> list[Path]:
    candidates: list[Path] = []
    card_core = card / "Cores" / core_name
    if card_core.is_dir():
        candidates.extend(sorted(p for p in card_core.iterdir() if p.is_file()))
    for rel in (
        Path("Platforms") / f"{platform}.json",
        Path("Platforms") / "_images" / f"{platform}.bin",
    ):
        p = card / rel
        if p.is_file():
            candidates.append(p)

    caches_to_clear: list[Path] = []
    for cname in CATALOG_CACHES:
        cp = card / "System" / cname
        if cp.is_file():
            candidates.append(cp)
            caches_to_clear.append(cp)

    for src in candidates:
        rel = src.relative_to(card)
        copy_and_verify(src, backup_dir / rel)

    print(f"OK: backed up and SHA-256 verified {len(candidates)} file(s) -> {backup_dir.relative_to(ROOT)}")
    return caches_to_clear


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--card", type=Path, default=Path("/Volumes/Pock"))
    ap.add_argument("--core", default="alfatreze.SpectrumDeck")
    ap.add_argument("--platform", default="spectrumdeck")
    ap.add_argument("--carry-assets-from-platform", default="zxspectrum")
    ap.add_argument("--carry-rom-from-core", default="dave18.ZXSpectrum")
    ap.add_argument("--backup-dir", type=Path, default=None)
    ap.add_argument("--yes", action="store_true", help="Actually write to card and eject")
    ap.add_argument("--no-eject", action="store_true", help="Skip diskutil eject after verified write")
    args = ap.parse_args(argv)

    card = args.card
    if not card.is_dir() or not (card / "Cores").is_dir():
        print(f"FAIL: {card} is not a mounted Analogue Pocket SD card (missing Cores/)")
        return 1

    local_core = ROOT / "dist" / "Cores" / args.core
    local_bitstream = local_core / "bitstream.rbf_r"
    if not local_bitstream.is_file():
        print(f"FAIL: missing local bitstream {local_bitstream}; run package_pocket_release.py first")
        return 1

    json_chk = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_pocket_json.py"), str(local_core)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if json_chk.returncode != 0:
        print(f"FAIL: local JSON validation failed:\n{json_chk.stdout}\n{json_chk.stderr}")
        return 1

    ops, touched_dirs = gather_copy_ops(
        card,
        args.core,
        args.platform,
        args.carry_assets_from_platform,
        args.carry_rom_from_core,
    )
    caches_present = [card / "System" / c for c in CATALOG_CACHES if (card / "System" / c).is_file()]
    ts = time.strftime("%Y%m%d-%H%M%S")
    backup_dir = args.backup_dir or (ROOT / "build" / "card-backups" / f"{card.name}-{ts}")

    if not args.yes:
        print(f"DRY RUN: card={card} backup={backup_dir.relative_to(ROOT)}")
        for src, dst in ops:
            print(f"  COPY  {src} -> {dst}")
        for cp in caches_present:
            print(f"  CLEAR {cp} (after verified backup)")
        if not args.no_eject:
            print(f"  EJECT {card}")
        print("Re-run with --yes to apply.")
        return 0

    caches_to_clear = backup_and_verify(card, backup_dir, args.core, args.platform)
    for src, dst in ops:
        copy_and_verify(src, dst)
    print(f"OK: copied and SHA-256 verified {len(ops)} file(s) onto {card}")

    card_json_chk = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_pocket_json.py"), str(card / "Cores" / args.core)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if card_json_chk.returncode != 0:
        print(f"FAIL: card JSON validation failed:\n{card_json_chk.stdout}\n{card_json_chk.stderr}")
        return 1

    pkg_chk = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "check_package.py"),
            str(ROOT / "dist" / "Cores" / args.core / "bitstream.rbf_r"),
            str(card / "Cores" / args.core / "bitstream.rbf_r"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if pkg_chk.returncode != 0:
        print(f"FAIL: card bitstream SHA-256 check failed:\n{pkg_chk.stdout}\n{pkg_chk.stderr}")
        return 1
    print(f"OK: card package verified ({pkg_chk.stdout.strip()})")

    for cp in caches_to_clear:
        cp.unlink()
    print(f"OK: cleared {len(caches_to_clear)} catalog cache file(s) in {card / 'System'}")

    junk_removed = clean_scoped_junk(touched_dirs)
    print(f"OK: scoped cleanup removed {junk_removed} macOS metadata file(s)")

    if not args.no_eject:
        ej = subprocess.run(["diskutil", "eject", str(card)], capture_output=True, text=True, check=False)
        if ej.returncode != 0:
            print(f"FAIL: diskutil eject {card} failed:\n{ej.stdout}\n{ej.stderr}")
            return 1
        print(f"OK: safely ejected {card}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
