#!/usr/bin/env python3
"""Generate or convert a 320x288 SpectrumDeck boot splash (SDKSPL1 format).

Writes:
  - assets/branding/splash.bin
  - assets/branding/splash-320x288.png
  - dist/Assets/spectrumdeck/alfatreze.SpectrumDeck/splash.bin
"""
import argparse
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import font_atlas  # noqa: E402
import renderer_reference as rr  # noqa: E402
import text_fold  # noqa: E402

WIDTH = 320
HEIGHT = 288
SPLASH_MAGIC = b"SDKSPL1\x00"
HEADER_STRUCT = struct.Struct("<8sHHI")
PALETTE_COLORS = 224
PALETTE_BYTES = PALETTE_COLORS * 3
PIXEL_BYTES = WIDTH * HEIGHT
TOTAL_BYTES = HEADER_STRUCT.size + PALETTE_BYTES + PIXEL_BYTES

DEFAULT_BIN = ROOT / "assets/branding/splash.bin"
DEFAULT_PNG = ROOT / "assets/branding/splash-320x288.png"
DEFAULT_DIST_BIN = ROOT / "dist/Assets/spectrumdeck/alfatreze.SpectrumDeck/splash.bin"


def _draw_pixel_text_centered(im: Image.Image, font_bytes: bytes, y_baseline: int, text: str, color: tuple[int, int, int]) -> None:
    atlas = font_atlas.decode(font_bytes)
    folded = text_fold.fold_text(text)
    w = rr.measure_text(atlas, folded)
    x = (WIDTH - w) // 2
    font_atlas.draw_text(im, atlas, (x, y_baseline), folded, color)


def render_default_splash() -> Image.Image:
    """Create a crisp 320x288 Sinclair-authentic SpectrumDeck loading image."""
    ink = (0x10, 0x10, 0x10)
    card = (0x18, 0x18, 0x1B)
    border = (0x2E, 0x2E, 0x34)
    paper = (0xF5, 0xF3, 0xE8)
    muted = (0xB7, 0xB7, 0xAA)
    stripes = [
        (0xFF, 0x51, 0x4B),  # Red
        (0xEF, 0xD3, 0x47),  # Yellow
        (0x57, 0xB8, 0x79),  # Green
        (0x48, 0xBB, 0xCE),  # Cyan
    ]

    im = Image.new("RGB", (WIDTH, HEIGHT), ink)
    draw = ImageDraw.Draw(im)

    # Subtle inset panel frame
    draw.rectangle((10, 10, WIDTH - 11, HEIGHT - 11), fill=ink, outline=border, width=1)
    draw.rectangle((14, 14, WIDTH - 15, HEIGHT - 15), fill=card)

    # Crisp diagonal ZX Spectrum 4-color ribbon in the lower-right corner
    band_w = 18
    base_x = WIDTH - 15
    base_y = HEIGHT - 15
    for idx, col in enumerate(stripes):
        offset = (3 - idx) * band_w
        # 45-degree band spanning bottom edge to right edge inside the inner card
        poly = [
            (base_x - 108 + offset, base_y),
            (base_x - 108 + offset + band_w - 1, base_y),
            (base_x, base_y - 108 + offset + band_w - 1),
            (base_x, base_y - 108 + offset),
        ]
        draw.polygon(poly, fill=col)

    # Mask ribbon strictly inside the inner card frame
    draw.rectangle((0, 0, WIDTH - 1, 13), fill=ink)
    draw.rectangle((0, HEIGHT - 14, WIDTH - 1, HEIGHT - 1), fill=ink)
    draw.rectangle((0, 0, 13, HEIGHT - 1), fill=ink)
    draw.rectangle((WIDTH - 14, 0, WIDTH - 1, HEIGHT - 1), fill=ink)
    draw.rectangle((10, 10, WIDTH - 11, HEIGHT - 11), outline=border, width=1)

    # Centered Departure Mono SpectrumDeck wordmark (164x20)
    fontroot = ROOT / "assets/fonts/spectrumdeck-v1"
    sprite = rr.decode_wordmark_sprite((fontroot / "wordmark-sprite.bin").read_bytes())
    sw, sh, stride, bitmap = sprite["width"], sprite["height"], sprite["stride"], sprite["bitmap"]
    wx = (WIDTH - sw) // 2
    wy = 104
    for py in range(sh):
        for px in range(sw):
            if bitmap[py * stride + (px // 8)] & (1 << (px % 8)):
                im.putpixel((wx + px, wy + py), paper)

    # Matching 4-color Sinclair accent bar directly beneath wordmark
    seg_w = sw // 4
    for i, col in enumerate(stripes):
        sx = wx + i * seg_w
        draw.rectangle((sx, wy + sh + 6, sx + seg_w - 1, wy + sh + 9), fill=col)

    # Crisp Tamzen pixel typography
    f12r = (fontroot / "tamzen-12-regular.bin").read_bytes()
    f12b = (fontroot / "tamzen-12-bold.bin").read_bytes()
    _draw_pixel_text_centered(im, f12r, 154, "ZX SPECTRUM FOR ANALOGUE POCKET", muted)

    # Bottom status line aligned safely away from diagonal corner stripes
    draw.rectangle((28, 232, 168, 232), fill=border)
    atlas12b = font_atlas.decode(f12b)
    font_atlas.draw_text(im, atlas12b, (28, 250), "LOADING...", stripes[1])

    return im


def load_and_fit_image(path: Path) -> Image.Image:
    """Fit a custom image cleanly into 320x288 (preserve aspect with centered crop/letterbox)."""
    src = Image.open(path).convert("RGB")
    if src.size == (WIDTH, HEIGHT):
        return src
    scale = min(WIDTH / src.width, HEIGHT / src.height)
    nw = max(1, round(src.width * scale))
    nh = max(1, round(src.height * scale))
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (WIDTH, HEIGHT), (0x10, 0x10, 0x10))
    canvas.paste(resized, ((WIDTH - nw) // 2, (HEIGHT - nh) // 2))
    return canvas


def pack_splash_bin(im: Image.Image) -> bytes:
    """Quantize a 320x288 RGB image to 224 indices (32..255) and pack SDKSPL1."""
    if im.size != (WIDTH, HEIGHT):
        raise ValueError(f"Expected {WIDTH}x{HEIGHT} image, got {im.size}")
    quant = im.convert("RGB").quantize(
        colors=PALETTE_COLORS,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    )
    raw_pal = quant.getpalette() or []
    pal = bytes(raw_pal[:PALETTE_BYTES])
    if len(pal) < PALETTE_BYTES:
        pal += bytes(PALETTE_BYTES - len(pal))
    pixels = bytes(p + 32 for p in quant.tobytes())
    if len(pixels) != PIXEL_BYTES:
        raise ValueError(f"Unexpected pixel payload size {len(pixels)}")
    header = HEADER_STRUCT.pack(SPLASH_MAGIC, WIDTH, HEIGHT, 0)
    blob = header + pal + pixels
    if len(blob) != TOTAL_BYTES:
        raise ValueError(f"Unexpected blob size {len(blob)}")
    return blob


def decode_splash_bin(blob: bytes) -> tuple[list[tuple[int, int, int]], bytes]:
    """Decode SDKSPL1 blob into 224 RGB palette tuples (for indices 32..255) and raw pixel indices."""
    if len(blob) != TOTAL_BYTES:
        raise ValueError(f"Invalid splash size {len(blob)} != {TOTAL_BYTES}")
    magic, w, h, flags = HEADER_STRUCT.unpack_from(blob, 0)
    if magic != SPLASH_MAGIC or w != WIDTH or h != HEIGHT or flags != 0:
        raise ValueError("Invalid SDKSPL1 header")
    pal_off = HEADER_STRUCT.size
    pix_off = pal_off + PALETTE_BYTES
    pal_raw = blob[pal_off:pix_off]
    colors = [(pal_raw[i * 3], pal_raw[i * 3 + 1], pal_raw[i * 3 + 2]) for i in range(PALETTE_COLORS)]
    pixels = blob[pix_off:]
    if any(p < 32 for p in pixels):
        raise ValueError("Splash pixels must stay in indices 32..255")
    return colors, pixels


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 320x288 SDKSPL1 SpectrumDeck boot splash.")
    parser.add_argument("--input", type=Path, help="Optional PNG/JPG image to convert instead of default art.")
    parser.add_argument("--out", type=Path, default=DEFAULT_BIN, help="Output splash.bin path.")
    parser.add_argument("--png", type=Path, default=DEFAULT_PNG, help="Output 320x288 PNG preview path.")
    parser.add_argument("--dist-out", type=Path, default=DEFAULT_DIST_BIN, help="Dist asset splash.bin path.")
    args = parser.parse_args()

    im = load_and_fit_image(args.input) if args.input else render_default_splash()
    blob = pack_splash_bin(im)

    for target in (args.out, args.dist_out):
        if target:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blob)

    if args.png:
        args.png.parent.mkdir(parents=True, exist_ok=True)
        im.save(args.png)

    print(f"OK: wrote {len(blob)} bytes ({WIDTH}x{HEIGHT} SDKSPL1) -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
