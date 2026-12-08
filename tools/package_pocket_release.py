#!/usr/bin/env python3
"""Package an openFPGA Analogue Pocket release for alfatreze.SpectrumDeck.

Stages:
  - dist/Cores/alfatreze.SpectrumDeck/{core,audio,data,input,interact,updaters,variants,video}.json
  - dist/Cores/alfatreze.SpectrumDeck/{bitstream.rbf_r,icon.bin,info.txt}
  - dist/Platforms/spectrumdeck.json
  - dist/Platforms/_images/spectrumdeck.bin (521x165 raw 16-bit LE monochrome, 90 CCW)
  - dist/Assets/spectrumdeck/{common,alfatreze.SpectrumDeck}/
  - build/releases/alfatreze.SpectrumDeck_<version>_<date>.zip (SD-root extractable)
  - build/previews/{platform_spectrumdeck_banner,author_icon_alfatreze}.png
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BITSTREAM = ROOT / "build" / "core.rbf_r"
DEFAULT_TEMPLATE_CORE = ROOT / "dist" / "Cores" / "dave18.ZXSpectrum"
DEFAULT_TAU_ICON = ROOT / "dist" / "Cores" / "alfatreze.SpectrumDeck" / "icon.bin"
DEFAULT_PLATFORM_ARTWORK = ROOT / "assets" / "platform-artwork.png"

BANNER_W = 521
BANNER_H = 165
ICON_SIZE = 36
SCALE = 4

AUTHOR = "alfatreze"
SHORTNAME = "SpectrumDeck"
CORE_DIR_NAME = f"{AUTHOR}.{SHORTNAME}"
PLATFORM_ID = "spectrumdeck"
DEFAULT_VERSION = "1.0.0"
DEFAULT_DATE = "2026-12-08"
POCKET_SYNC_PLUGIN_URL = "https://github.com/alfatreze/spectrumdeck-pocket-sync"


def load_font(path: str, size: int, index: int = 0) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size, index=index)


def encode_pocket_bin(img: Image.Image) -> bytes:
    """Encode an upright grayscale image into Analogue Pocket's 90-deg CCW 16-bit LE format."""
    gray = img.convert("L")
    w, h = gray.size
    px = gray.load()
    out = bytearray(w * h * 2)
    for x in range(w):
        row_out = w - 1 - x
        for y in range(h):
            out[(row_out * h + y) * 2] = px[x, y]
    return bytes(out)


def load_platform_banner(artwork_path: Path = DEFAULT_PLATFORM_ARTWORK) -> Image.Image:
    """Load custom 521x165 monochrome platform artwork when present, falling back to procedural banner."""
    if not artwork_path.is_file():
        return render_platform_banner()
    with Image.open(artwork_path) as src:
        if "A" in src.getbands():
            rgba = src.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (0, 0, 0, 255))
            img = Image.alpha_composite(bg, rgba).convert("RGB")
        else:
            img = src.convert("RGB")
        if img.size != (BANNER_W, BANNER_H):
            img = img.resize((BANNER_W, BANNER_H), Image.Resampling.LANCZOS)
        return img.convert("L")


def decode_pocket_bin(raw: bytes, width: int, height: int) -> Image.Image:
    """Decode an Analogue Pocket 90-deg CCW 16-bit LE monochrome image back to upright PNG."""
    expected = width * height * 2
    if len(raw) != expected:
        raise ValueError(f"Expected {expected} bytes for {width}x{height}, got {len(raw)}")
    img = Image.new("L", (width, height))
    px = img.load()
    for x in range(width):
        row_in = width - 1 - x
        for y in range(height):
            px[x, y] = raw[(row_in * height + y) * 2]
    return img


def render_platform_banner() -> Image.Image:
    """Render a 521x165 instrument-minimalist SpectrumDeck platform banner."""
    w, h = BANNER_W * SCALE, BANNER_H * SCALE
    img = Image.new("L", (w, h), 8)
    draw = ImageDraw.Draw(img)

    # Outer subtle graticule grid matching TAUa oscilloscope framing
    grid_step = 44 * SCALE
    cx, cy = w // 2, int(h * 0.66)
    for gx in range(cx % grid_step, w, grid_step):
        draw.line([(gx, 0), (gx, h)], fill=20, width=SCALE)
    for gy in range(cy % grid_step, h, grid_step):
        draw.line([(0, gy), (w, gy)], fill=20, width=SCALE)

    # Primary crosshair axes and fine division ticks
    draw.line([(cx, 0), (cx, h)], fill=40, width=SCALE)
    draw.line([(0, cy), (w, cy)], fill=40, width=SCALE)
    tick_step = 11 * SCALE
    tick_half = 4 * SCALE
    for tx in range(cx % tick_step, w, tick_step):
        draw.line([(tx, cy - tick_half), (tx, cy + tick_half)], fill=52, width=SCALE)
    for ty in range(cy % tick_step, h, tick_step):
        draw.line([(cx - tick_half, ty), (cx + tick_half, ty)], fill=52, width=SCALE)

    # Four monochrome stepped diagonal Spectrum signature stripes in lower-right corner
    stripe_lums = [54, 92, 134, 184]
    stripe_w = 18 * SCALE
    gap = 4 * SCALE
    base_x = w - 185 * SCALE
    for i, lum in enumerate(stripe_lums):
        x0 = base_x + i * (stripe_w + gap)
        poly = [
            (x0 + 82 * SCALE, h - 82 * SCALE),
            (x0 + 82 * SCALE + stripe_w, h - 82 * SCALE),
            (x0 + stripe_w, h),
            (x0, h),
        ]
        draw.polygon(poly, fill=lum)

    # Subtle top-left graticule index ("ZX")
    mono_font = load_font("/System/Library/Fonts/SFNSMono.ttf", 11 * SCALE)
    draw.text((14 * SCALE, 12 * SCALE), "ZX", fill=84, font=mono_font)

    # Centered primary wordmark
    title_font = load_font("/System/Library/Fonts/HelveticaNeue.ttc", 42 * SCALE, index=1)
    title = "SpectrumDeck"
    bbox = draw.textbbox((0, 0), title, font=title_font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (w - tw) // 2 - bbox[0]
    ty = (h - th) // 2 - bbox[1] - 4 * SCALE

    # Clear background legibility band immediately behind characters
    draw.rectangle(
        [tx + bbox[0] - 10 * SCALE, ty + bbox[1] - 6 * SCALE, tx + bbox[2] + 10 * SCALE, ty + bbox[3] + 6 * SCALE],
        fill=8,
    )
    draw.text((tx, ty), title, fill=248, font=title_font)

    return img.resize((BANNER_W, BANNER_H), Image.Resampling.LANCZOS)


def build_updaters_json() -> dict:
    """Return Pocket Sync / pupdate plugin recommendation metadata for this core."""
    return {"plugins": [POCKET_SYNC_PLUGIN_URL]}


def build_core_json(version: str, date_release: str) -> dict:
    return {
        "core": {
            "magic": "APF_VER_1",
            "metadata": {
                "platform_ids": [PLATFORM_ID],
                "shortname": SHORTNAME,
                "description": "ZX Spectrum core with Cover UI & PicoRV32 Companion",
                "author": AUTHOR,
                "url": "https://github.com/alfatreze/SpectrumDeck",
                "version": version,
                "date_release": date_release,
            },
            "framework": {
                "target_product": "Analogue Pocket",
                "version_required": "2.1",
                "sleep_supported": True,
                "dock": {
                    "supported": True,
                    "analog_output": False,
                },
                "hardware": {
                    "link_port": False,
                    "cartridge_adapter": -1,
                },
            },
            "cores": [
                {
                    "name": "default",
                    "id": 0,
                    "filename": "bitstream.rbf_r",
                }
            ],
        }
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bitstream", type=Path, default=DEFAULT_BITSTREAM)
    ap.add_argument("--icon", type=Path, default=DEFAULT_TAU_ICON)
    ap.add_argument("--version", default=DEFAULT_VERSION)
    ap.add_argument("--date", default=DEFAULT_DATE)
    ap.add_argument(
        "--include-demo-fixtures",
        action="store_true",
        help="Also bundle fixtures/library-v1 index.bin/artwork.bin (disabled by default to protect user libraries)",
    )
    args = ap.parse_args(argv)

    if not args.bitstream.is_file():
        print(f"FAIL: missing bitstream {args.bitstream}")
        return 1

    core_out = ROOT / "dist" / "Cores" / CORE_DIR_NAME
    core_out.mkdir(parents=True, exist_ok=True)
    icon_out = core_out / "icon.bin"
    if icon_out.is_file():
        icon_src = icon_out
    else:
        icon_src = args.icon
        if not icon_src.is_file():
            print(f"FAIL: missing author icon {icon_src}")
            return 1
    icon_bytes = icon_src.read_bytes()
    if len(icon_bytes) != ICON_SIZE * ICON_SIZE * 2:
        print(f"FAIL: icon.bin must be {ICON_SIZE * ICON_SIZE * 2} bytes, got {len(icon_bytes)}")
        return 1

    core_out.mkdir(parents=True, exist_ok=True)
    plat_dir = ROOT / "dist" / "Platforms"
    plat_img_dir = plat_dir / "_images"
    plat_img_dir.mkdir(parents=True, exist_ok=True)
    assets_common = ROOT / "dist" / "Assets" / PLATFORM_ID / "common"
    assets_core = ROOT / "dist" / "Assets" / PLATFORM_ID / CORE_DIR_NAME
    assets_common.mkdir(parents=True, exist_ok=True)
    assets_core.mkdir(parents=True, exist_ok=True)

    # Copy bitstream & icon
    rbf_bytes = args.bitstream.read_bytes()
    (core_out / "bitstream.rbf_r").write_bytes(rbf_bytes)
    if icon_src != icon_out:
        icon_out.write_bytes(icon_bytes)

    # Stage JSON metadata & sidecar files (preserve existing SpectrumDeck sidecars and data.json)
    (core_out / "core.json").write_text(json.dumps(build_core_json(args.version, args.date), indent=4) + "\n")
    (core_out / "updaters.json").write_text(json.dumps(build_updaters_json(), indent=4) + "\n")
    for fname in ("audio.json", "input.json", "interact.json", "variants.json", "video.json"):
        dst_json = core_out / fname
        if dst_json.is_file():
            continue
        src_json = DEFAULT_TEMPLATE_CORE / fname
        if not src_json.is_file():
            print(f"FAIL: missing template config {src_json}")
            return 1
        parsed = json.loads(src_json.read_text())
        dst_json.write_text(json.dumps(parsed, indent=4) + "\n")
    if not (core_out / "data.json").is_file():
        print(f"FAIL: missing {core_out / 'data.json'}")
        return 1

    # Stage core Tamzen font strikes + Tamzen license notice (and optional demo fixtures)
    font_dir = ROOT / "assets" / "fonts" / "spectrumdeck-v1"
    for font_name in ("tamzen-12-regular.bin", "tamzen-12-bold.bin", "tamzen-14-bold.bin", "tamzen-20-bold.bin"):
        font_src = font_dir / font_name
        if not font_src.is_file():
            print(f"FAIL: missing core font {font_src}")
            return 1
        shutil.copyfile(font_src, assets_core / font_name)
    tamzen_lic = font_dir / "Tamzen-LICENSE.txt"
    if not tamzen_lic.is_file():
        print(f"FAIL: missing Tamzen license {tamzen_lic}")
        return 1
    shutil.copyfile(tamzen_lic, assets_core / "Tamzen-LICENSE.txt")
    splash_src = ROOT / "assets" / "branding" / "splash.bin"
    if not splash_src.is_file():
        print(f"FAIL: missing boot splash {splash_src}")
        return 1
    shutil.copyfile(splash_src, assets_core / "splash.bin")
    fixture_dir = ROOT / "fixtures" / "library-v1"
    for asset_name in ("index.bin", "artwork.bin"):
        dst_asset = assets_core / asset_name
        asset_src = fixture_dir / asset_name
        if args.include_demo_fixtures:
            if asset_src.is_file():
                shutil.copyfile(asset_src, dst_asset)
        elif dst_asset.is_file():
            dst_asset.unlink()

    info_lines = [
        f"{SHORTNAME} ({args.version})",
        f"Author: {AUTHOR}",
        "",
        "* 320x288 Cover-Art Library, Action Tray, Virtual Keyboard & Per-Game Settings",
        "* Multi-Tape Swap, Hardware Save States / Memories & Sleep/Wake support",
        "* 16 Screen FX (2x Scalers/CRT/PAL/Phosphor) & 14 Audio FX (x3 Strengths, Pocket Spk), ULA+ & 48K/128K/+2A/+3/Pentagon",
        "* Supports TAP / TZX / Z80 / SNA with non-blocking boot.rom recovery",
        "* Durable dual-gen A/B controls & per-game overrides saved to controls.sav",
    ]
    (core_out / "info.txt").write_text("\n".join(info_lines) + "\n")

    # Platform JSON & generated 521x165 monochrome banner
    platform_json = {
        "platform": {
            "category": "Computer",
            "name": "SpectrumDeck",
            "year": 2026,
            "manufacturer": AUTHOR,
        }
    }
    (plat_dir / f"{PLATFORM_ID}.json").write_text(json.dumps(platform_json, indent=4) + "\n")

    banner_img = load_platform_banner()
    banner_bytes = encode_pocket_bin(banner_img)
    (plat_img_dir / f"{PLATFORM_ID}.bin").write_bytes(banner_bytes)

    # Asset placeholders for SD card layout
    (assets_common / "PLACE_GAMES_HERE.txt").write_text("Place ZX Spectrum tape, snapshot, and disk files here.\n")
    (assets_core / "PLACE_BOOT_ROM_HERE.txt").write_text("Place boot.rom here before launching SpectrumDeck on Pocket.\n")

    # Round-trip preview PNGs for visual verification
    preview_dir = ROOT / "build" / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    decode_pocket_bin(banner_bytes, BANNER_W, BANNER_H).save(preview_dir / "platform_spectrumdeck_banner.png")
    decode_pocket_bin(icon_bytes, ICON_SIZE, ICON_SIZE).save(preview_dir / "author_icon_alfatreze.png")

    # Verify required compliance files exist before writing the release ZIP
    licenses_dir = ROOT / "LICENSES"
    required_compliance = [
        ROOT / "LICENSE",
        ROOT / "NOTICE.md",
        licenses_dir / "GPL-3.0.txt",
        licenses_dir / "MIT.txt",
    ]
    missing_compliance = [p for p in required_compliance if not p.is_file()]
    if missing_compliance:
        missing_str = ", ".join(str(p.relative_to(ROOT)) for p in missing_compliance)
        print(f"FAIL: missing required compliance file(s): {missing_str}")
        return 1

    # SD-root release zip (Cores/, Platforms/, Assets/ only)
    rel_dir = ROOT / "build" / "releases"
    rel_dir.mkdir(parents=True, exist_ok=True)
    zip_path = rel_dir / f"{CORE_DIR_NAME}_{args.version}_{args.date}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(core_out.iterdir()):
            if file_path.is_file() and not file_path.name.startswith("."):
                zf.write(file_path, f"Cores/{CORE_DIR_NAME}/{file_path.name}")
        zf.write(ROOT / "LICENSE", f"Cores/{CORE_DIR_NAME}/LICENSE")
        zf.write(ROOT / "NOTICE.md", f"Cores/{CORE_DIR_NAME}/NOTICE.md")
        for lic_path in sorted(licenses_dir.iterdir()):
            if lic_path.is_file() and not lic_path.name.startswith("."):
                zf.write(lic_path, f"Cores/{CORE_DIR_NAME}/LICENSES/{lic_path.name}")
        zf.write(plat_dir / f"{PLATFORM_ID}.json", f"Platforms/{PLATFORM_ID}.json")
        zf.write(plat_img_dir / f"{PLATFORM_ID}.bin", f"Platforms/_images/{PLATFORM_ID}.bin")
        for file_path in sorted(assets_common.iterdir()):
            if file_path.is_file() and not file_path.name.startswith("."):
                zf.write(file_path, f"Assets/{PLATFORM_ID}/common/{file_path.name}")
        for file_path in sorted(assets_core.iterdir()):
            if file_path.is_file() and not file_path.name.startswith("."):
                zf.write(file_path, f"Assets/{PLATFORM_ID}/{CORE_DIR_NAME}/{file_path.name}")

    sha = hashlib.sha256(rbf_bytes).hexdigest()
    print(f"OK: packaged {CORE_DIR_NAME} zip={zip_path.relative_to(ROOT)} bitstream_sha256={sha[:12]} banner={len(banner_bytes)}B icon={len(icon_bytes)}B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
