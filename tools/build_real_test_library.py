#!/usr/bin/env python3
"""Build a gitignored real-title + clean-room diagnostic test library for SpectrumDeck.

Extracts playable .tzx/.tap/.z80 releases from gitignored games/local-media/,
synthesizes two clean-room diagnostic .sna snapshots, converts .jpg/.scr covers
into per-cover 224-color SDEKART1 v1.1 tiles, and compiles SDEKIDX1 v1.1.

Outputs strictly to gitignored build/real-library/:
  - build/real-library/common/games/<slug>.<ext>
  - build/real-library/alfatreze.SpectrumDeck/{index.bin,artwork.bin}
  - build/real-library/{manifest.json,cover-sheet.png,publication.json}
"""
from __future__ import annotations

import hashlib
import json
import shutil
import struct
import uuid
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

from catalog import (
    compile_catalog,
    decode_artwork,
    decode_catalog,
    encode_artwork_v11,
    quantize_cover_image,
    sort_alias,
)
from font_atlas import ROOT, decode as decode_font, draw_text

MEDIA_ROOT = ROOT / "games" / "local-media"
OUT_ROOT = ROOT / "build" / "real-library"
GAMES_OUT = OUT_ROOT / "common" / "games"
CORE_ASSETS_OUT = OUT_ROOT / "alfatreze.SpectrumDeck"

# Canonical UI palette 0..11 matching src/companion/sd_gfx.c + build_library_fixture.py.
UI_COLORS_RGB = [
    (0x10, 0x10, 0x10),  # 0: ink background
    (0xF5, 0xF3, 0xE8),  # 1: cream paper
    (0xB7, 0xB7, 0xAA),  # 2: muted label
    (0xFF, 0x51, 0x4B),  # 3: SpectrumDeck red
    (0xEF, 0xD3, 0x47),  # 4: yellow
    (0x57, 0xB8, 0x79),  # 5: green
    (0x48, 0xBB, 0xCE),  # 6: cyan
    (0x5D, 0x8F, 0xDB),  # 7: blue
    (0x1C, 0x1C, 0x1E),  # 8: elevated dark panel
    (0x3A, 0x3A, 0x3C),  # 9: hairline divider
    (0xD2, 0xCE, 0xC2),  # 10: light divider on paper
    (0x5C, 0x5C, 0x56),  # 11: subtle dark text on paper
]

COLLECTIONS = ["Arcade", "Racing", "Strategy", "Simulation", "Diag"]
COLL_BIT = {name: 1 << idx for idx, name in enumerate(COLLECTIONS)}

NAMESPACE_UUID = uuid.UUID("7f3b9a20-4c18-5d42-9c10-500000000001")

# Standard ZX Spectrum RGB888 palette (normal 0xD7, bright 0xFF).
ZX_RGB_NORMAL = [
    (0x00, 0x00, 0x00),
    (0x00, 0x00, 0xD7),
    (0xD7, 0x00, 0x00),
    (0xD7, 0x00, 0xD7),
    (0x00, 0xD7, 0x00),
    (0x00, 0xD7, 0xD7),
    (0xD7, 0xD7, 0x00),
    (0xD7, 0xD7, 0xD7),
]
ZX_RGB_BRIGHT = [
    (0x00, 0x00, 0x00),
    (0x00, 0x00, 0xFF),
    (0xFF, 0x00, 0x00),
    (0xFF, 0x00, 0xFF),
    (0x00, 0xFF, 0x00),
    (0x00, 0xFF, 0xFF),
    (0xFF, 0xFF, 0x00),
    (0xFF, 0xFF, 0xFF),
]


def ui_base_palette_768() -> bytes:
    pal = bytearray(768)
    for i, (r, g, b) in enumerate(UI_COLORS_RGB):
        pal[i * 3 : i * 3 + 3] = bytes((r, g, b))
    return bytes(pal)


def scr_to_image(scr_bytes: bytes) -> Image.Image:
    """Decode a 6912-byte ZX Spectrum .scr screen dump into a 256x192 RGB888 Image."""
    if len(scr_bytes) != 6912:
        raise ValueError(f"Expected 6912-byte .scr, got {len(scr_bytes)}")
    im = Image.new("RGB", (256, 192))
    px = im.load()
    for y in range(192):
        row_off = ((y & 0xC0) << 5) | ((y & 0x07) << 8) | ((y & 0x38) << 2)
        attr_row = 6144 + (y >> 3) * 32
        for x_byte in range(32):
            pix_byte = scr_bytes[row_off + x_byte]
            attr = scr_bytes[attr_row + x_byte]
            pal = ZX_RGB_BRIGHT if (attr & 0x40) else ZX_RGB_NORMAL
            ink = pal[attr & 0x07]
            paper = pal[(attr >> 3) & 0x07]
            x0 = x_byte * 8
            for bit in range(8):
                px[x0 + bit, y] = ink if (pix_byte & (0x80 >> bit)) else paper
    return im


def load_cover_image(path: Path) -> Image.Image:
    """Load a .jpg/.png/.gif or 6912-byte .scr file into an RGB888 Pillow Image."""
    if path.suffix.lower() == ".scr":
        return scr_to_image(path.read_bytes())
    return Image.open(path).convert("RGB")


def render_synthetic_cover(
    title_top: str,
    title_bot: str,
    badge: str,
    accent: tuple[int, int, int],
    bg_tint: tuple[int, int, int],
    fonts: dict,
) -> Image.Image:
    """Render a crisp 160x208 (scales cleanly to 80x104) cassette-card cover via Pillow."""
    sw, sh = 160, 208
    im = Image.new("RGB", (sw, sh), bg_tint)
    px = im.load()
    for y in range(sh):
        t = y / (sh - 1)
        for x in range(sw):
            u = x / (sw - 1)
            r = max(0, min(255, int(bg_tint[0] + 24 * (1 - t) + 14 * u)))
            g = max(0, min(255, int(bg_tint[1] + 18 * t + 12 * (1 - u))))
            b = max(0, min(255, int(bg_tint[2] + 28 * (1 - u) + 10 * t)))
            px[x, y] = (r, g, b)

    draw = ImageDraw.Draw(im)
    draw.rectangle((4, 4, sw - 5, sh - 5), outline=(245, 243, 232), width=2)
    draw.rectangle((10, 10, sw - 11, 48), fill=(16, 16, 18))
    draw_text(im, fonts["14b"], (16, 28), title_top, (245, 243, 232))
    draw_text(im, fonts["12b"], (16, 43), title_bot, accent)

    # Diagonal SpectrumDeck 4-color accent stripes
    stripe_cols = [
        (0xFF, 0x51, 0x4B),
        (0xEF, 0xD3, 0x47),
        (0x57, 0xB8, 0x79),
        (0x48, 0xBB, 0xCE),
    ]
    for i, col in enumerate(stripe_cols):
        x0 = 12 + i * 34
        draw.rectangle((x0, 54, x0 + 32, 60), fill=col)

    # Center graphic badge
    cx, cy = sw // 2, 118
    draw.rectangle((18, 72, sw - 19, 164), fill=(18, 18, 24), outline=accent, width=2)
    draw.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), outline=accent, width=3)
    draw.polygon([(cx, cy - 18), (cx + 18, cy + 14), (cx - 18, cy + 14)], fill=accent)

    draw.rectangle((10, sh - 32, sw - 11, sh - 10), fill=(16, 16, 18))
    draw_text(im, fonts["12b"], (16, sh - 15), badge, (245, 243, 232))
    return im


def build_diag_48k_border_sna() -> bytes:
    """Build clean-room 49,179 B 48K .sna: SP=0xFF40 -> RETN to 0x8000, attr bars + border stripes."""
    header = bytearray(27)
    header[0] = 0x3F  # I
    header[19] = 0x04  # IFF2 = 1 (bit 2)
    struct.pack_into("<H", header, 23, 0xFF40)  # SP = 0xFF40
    header[25] = 0x01  # IM 1
    header[26] = 0x02  # Border = 2 (red)

    ram = bytearray(49152)  # 0x4000..0xFFFF

    # Pre-seed bitmap rows in 0x4000..0x57FF with crisp horizontal bars so INK/PAPER contrast is visible.
    for y in range(192):
        row_off = ((y & 0xC0) << 5) | ((y & 0x07) << 8) | ((y & 0x38) << 2)
        pat = 0xF0 if ((y // 4) & 1) == 0 else 0x0F
        ram[row_off : row_off + 32] = bytes([pat]) * 32

    # Stack top at 0xFF40 (offset 0xBF40 in RAM): return address 0x8000 for ROM 0x0072 RETN.
    struct.pack_into("<H", ram, 0xFF40 - 0x4000, 0x8000)

    # Z80 routine assembled at 0x8000 (RAM offset 0x4000):
    #   DI
    #   LD HL, 0x5800
    #   LD C, 24
    #   LD A, 0x47       ; bright white on black
    # row_loop:
    #   LD B, 32
    # col_loop:
    #   LD (HL), A
    #   INC HL
    #   DJNZ col_loop
    #   ADD A, 0x08
    #   AND 0x38
    #   OR 0x47
    #   DEC C
    #   JR NZ, row_loop
    #   LD A, 0x02       ; red border
    # border_loop:
    #   OUT (0xFE), A
    #   LD B, 0x30
    # delay_loop:
    #   DJNZ delay_loop
    #   XOR 0x07         ; alternate border 2 (red) <-> 5 (cyan)
    #   JR border_loop
    code = bytearray()
    code += bytes([0xF3])  # DI
    code += bytes([0x21, 0x00, 0x58])  # LD HL, 0x5800
    code += bytes([0x0E, 24])  # LD C, 24
    code += bytes([0x3E, 0x47])  # LD A, 0x47
    row_loop = len(code)
    code += bytes([0x06, 32])  # LD B, 32
    col_loop = len(code)
    code += bytes([0x77, 0x23])  # LD (HL), A ; INC HL
    code += bytes([0x10, (col_loop - (len(code) + 2)) & 0xFF])  # DJNZ col_loop
    code += bytes([0xC6, 0x08, 0xE6, 0x38, 0xF6, 0x47, 0x0D])  # ADD A,8; AND 0x38; OR 0x47; DEC C
    code += bytes([0x20, (row_loop - (len(code) + 2)) & 0xFF])  # JR NZ, row_loop
    code += bytes([0x3E, 0x02])  # LD A, 0x02
    border_loop = len(code)
    code += bytes([0xD3, 0xFE, 0x06, 0x30])  # OUT (0xFE), A ; LD B, 0x30
    delay_loop = len(code)
    code += bytes([0x10, (delay_loop - (len(code) + 2)) & 0xFF])  # DJNZ delay_loop
    code += bytes([0xEE, 0x07])  # XOR 0x07
    code += bytes([0x18, (border_loop - (len(code) + 2)) & 0xFF])  # JR border_loop

    ram[0x8000 - 0x4000 : 0x8000 - 0x4000 + len(code)] = code
    blob = bytes(header) + bytes(ram)
    assert len(blob) == 49179
    return blob


def build_diag_128k_ay_sna() -> bytes:
    """Build clean-room 131,103 B 128K .sna: 7FFD=0x13, PC=0xC000 in bank 3, bank-switch probe + AY tone."""
    header = bytearray(27)
    header[0] = 0x3F  # I
    header[19] = 0x04  # IFF2 = 1 (bit 2)
    struct.pack_into("<H", header, 23, 0xBFE0)  # SP in unpaged bank 2 (0x8000..0xBFFF)
    header[25] = 0x01  # IM 1
    header[26] = 0x05  # Border = 5 (cyan)

    # First 49,152 B = bank 5 (0x4000..0x7FFF), bank 2 (0x8000..0xBFFF), paged bank 3 (0xC000..0xFFFF).
    bank5 = bytearray(16384)
    for y in range(192):
        row_off = ((y & 0xC0) << 5) | ((y & 0x07) << 8) | ((y & 0x38) << 2)
        pat = 0xCC if ((y // 8) & 1) == 0 else 0x33
        bank5[row_off : row_off + 32] = bytes([pat]) * 32
    bank2 = bytearray(16384)
    bank3 = bytearray(16384)

    # Bank-switching probe helper copied to 0x8000 (bank 2) so 0xC000..0xFFFF can safely switch banks:
    #   LD A, 0xA5
    #   LD (0xC200), A      ; write 0xA5 to bank 3
    #   LD BC, 0x7FFD
    #   LD A, 0x11          ; page bank 1 at 0xC000
    #   OUT (C), A
    #   LD A, 0x5A
    #   LD (0xC200), A      ; write 0x5A to bank 1
    #   LD A, 0x13          ; restore bank 3 at 0xC000
    #   OUT (C), A
    #   LD A, (0xC200)
    #   CP 0xA5             ; Z=1 iff bank 3 preserved 0xA5 independently of bank 1
    #   RET
    probe = bytes([
        0x3E, 0xA5,              # LD A, 0xA5
        0x32, 0x00, 0xC2,        # LD (0xC200), A
        0x01, 0xFD, 0x7F,        # LD BC, 0x7FFD
        0x3E, 0x11,              # LD A, 0x11
        0xED, 0x79,              # OUT (C), A
        0x3E, 0x5A,              # LD A, 0x5A
        0x32, 0x00, 0xC2,        # LD (0xC200), A
        0x3E, 0x13,              # LD A, 0x13
        0xED, 0x79,              # OUT (C), A
        0x3A, 0x00, 0xC2,        # LD A, (0xC200)
        0xFE, 0xA5,              # CP 0xA5
        0xC9,                    # RET
    ])

    # Main code at 0xC000 in bank 3:
    #   DI
    #   LD HL, probe_src
    #   LD DE, 0x8000
    #   LD BC, len(probe)
    #   LDIR
    #   CALL 0x8000
    #   JR Z, pass
    #   LD A, 0x02        ; red border on bank-switch failure
    #   LD E, 0x17        ; white on red attr
    #   JR set_vis
    # pass:
    #   LD A, 0x05        ; cyan border on pass
    #   LD E, 0x68        ; bright black on cyan attr
    # set_vis:
    #   OUT (0xFE), A
    #   LD HL, 0x5800
    #   LD (HL), E
    #   LD DE, 0x5801
    #   LD BC, 767
    #   LDIR
    #   ; Initialize AY R0=0xFE, R1=0x00, R7=0x3E, R8=0x0C via 0xFFFD / 0xBFFD
    #   ...
    #   JR $
    code = bytearray()
    code += bytes([0xF3])  # DI
    ldir_src_patch = len(code) + 1
    code += bytes([0x21, 0x00, 0x00])  # LD HL, probe_src
    code += bytes([0x11, 0x00, 0x80])  # LD DE, 0x8000
    code += bytes([0x01, len(probe) & 0xFF, (len(probe) >> 8) & 0xFF])  # LD BC, len(probe)
    code += bytes([0xED, 0xB0])  # LDIR
    code += bytes([0xCD, 0x00, 0x80])  # CALL 0x8000
    jr_z_patch = len(code) + 1
    code += bytes([0x28, 0x00])  # JR Z, pass
    code += bytes([0x3E, 0x02, 0x1E, 0x17])  # LD A, 2 ; LD E, 0x17
    jr_vis_patch = len(code) + 1
    code += bytes([0x18, 0x00])  # JR set_vis
    pass_lbl = len(code)
    code[jr_z_patch] = (pass_lbl - (jr_z_patch + 1)) & 0xFF
    code += bytes([0x3E, 0x05, 0x1E, 0x68])  # LD A, 5 ; LD E, 0x68
    vis_lbl = len(code)
    code[jr_vis_patch] = (vis_lbl - (jr_vis_patch + 1)) & 0xFF
    code += bytes([0xD3, 0xFE])  # OUT (0xFE), A
    code += bytes([0x21, 0x00, 0x58])  # LD HL, 0x5800
    code += bytes([0x73])  # LD (HL), E
    code += bytes([0x11, 0x01, 0x58])  # LD DE, 0x5801
    code += bytes([0x01, 0xFF, 0x02])  # LD BC, 767
    code += bytes([0xED, 0xB0])  # LDIR

    # AY register writes: (reg, val)
    ay_writes = [
        (0, 0xFE),  # R0: Channel A fine tone (~436 Hz)
        (1, 0x00),  # R1: Channel A coarse tone
        (7, 0x3E),  # R7: Mixer (Channel A tone enabled)
        (8, 0x0C),  # R8: Channel A amplitude
    ]
    code += bytes([0x01, 0xFD, 0xFF])  # LD BC, 0xFFFD
    for idx, (reg, val) in enumerate(ay_writes):
        if idx > 0:
            code += bytes([0x06, 0xFF])  # LD B, 0xFF (BC = 0xFFFD)
        code += bytes([0x3E, reg, 0xED, 0x79])  # LD A, reg ; OUT (C), A
        code += bytes([0x06, 0xBF])  # LD B, 0xBF (BC = 0xBFFD)
        code += bytes([0x3E, val, 0xED, 0x79])  # LD A, val ; OUT (C), A

    code += bytes([0x18, 0xFE])  # JR $
    probe_src_addr = 0xC000 + len(code)
    struct.pack_into("<H", code, ldir_src_patch, probe_src_addr)
    code += probe

    bank3[: len(code)] = code

    ext_hdr = struct.pack("<HBB", 0xC000, 0x13, 0x00)  # PC=0xC000, 7FFD=0x13 (bank 3), TRDOS=0
    # Remaining 5 banks in next_sna_bank(0, 3) order: banks 0, 1, 4, 6, 7 (all zeroed).
    extra_banks = bytes(5 * 16384)
    blob = bytes(header) + bytes(bank5) + bytes(bank2) + bytes(bank3) + ext_hdr + extra_banks
    assert len(blob) == 131103
    return blob


def extract_zip_member(zip_rel: str, member_name: str, out_name: str) -> tuple[str, str, int]:
    """Extract one member from a zip under games/local-media/ into common/games/<out_name>."""
    zp = MEDIA_ROOT / zip_rel
    dst = GAMES_OUT / out_name
    with zipfile.ZipFile(zp) as zf:
        data = zf.read(member_name)
    dst.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    return f"common/games/{out_name}", sha, len(data)


def write_raw_media(data: bytes, out_name: str) -> tuple[str, str, int]:
    dst = GAMES_OUT / out_name
    dst.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    return f"common/games/{out_name}", sha, len(data)


def main() -> None:
    if OUT_ROOT.exists():
        shutil.rmtree(OUT_ROOT)
    GAMES_OUT.mkdir(parents=True, exist_ok=True)
    CORE_ASSETS_OUT.mkdir(parents=True, exist_ok=True)

    font_root = ROOT / "assets" / "fonts" / "spectrumdeck-v1"
    fonts = {
        "12r": decode_font((font_root / "tamzen-12-regular.bin").read_bytes()),
        "12b": decode_font((font_root / "tamzen-12-bold.bin").read_bytes()),
        "14b": decode_font((font_root / "tamzen-14-bold.bin").read_bytes()),
    }

    # Build synthetic diagnostic .sna snapshots
    diag48_bytes = build_diag_48k_border_sna()
    diag128_bytes = build_diag_128k_ay_sna()

    # Define the 9-title library (7 real titles from games/local-media + 2 clean-room diagnostics).
    entries = [
        {
            "title": "Auf Wiedersehen Monty",
            "details": "Gremlin Graphics (1987). Classic 48K/128K platformer.",
            "collections": ["Arcade"],
            "cover": load_cover_image(MEDIA_ROOT / "auf-wiedersehen-monty/cover/AufWiedersehenMonty.jpg"),
            "releases": [
                (
                    *extract_zip_member(
                        "auf-wiedersehen-monty/game/057-auf-wiedersehen-monty-e2baf66169.zip",
                        "Aufwiedersehen Monty - 128k.tzx",
                        "auf-wiedersehen-monty-128k.tzx",
                    ),
                    "tzx",
                    "128k",
                    "Gremlin Graphics 128K (TZX)",
                ),
                (
                    *extract_zip_member(
                        "auf-wiedersehen-monty/game/057-auf-wiedersehen-monty-e2baf66169.zip",
                        "Aufwiedersehen Monty - 48k.tzx",
                        "auf-wiedersehen-monty-48k.tzx",
                    ),
                    "tzx",
                    "48k",
                    "Gremlin Graphics 48K (TZX)",
                ),
                (
                    *extract_zip_member(
                        "auf-wiedersehen-monty/game/aufwiedersehenmonty.zip",
                        "MONTYAUF.TAP",
                        "auf-wiedersehen-monty.tap",
                    ),
                    "tap",
                    "48k",
                    "Gremlin Graphics (TAP)",
                ),
            ],
        },
        {
            "title": "Chase H.Q.",
            "details": "Ocean Software / Taito (1989). Arcade pursuit racer.",
            "collections": ["Racing", "Arcade"],
            "cover": render_synthetic_cover(
                "CHASE H.Q.", "OCEAN / TAITO", "128K TZX", (0xFF, 0x51, 0x4B), (36, 18, 22), fonts
            ),
            "releases": [
                (
                    *extract_zip_member(
                        "chase-h-q/game/001-chase-h-q-d058a3be5a.zip",
                        "Chase HQ - Side 1.tzx",
                        "chase-h-q-side1.tzx",
                    ),
                    "tzx",
                    "128k",
                    "Ocean Software Side 1 (TZX)",
                ),
                (
                    *extract_zip_member(
                        "chase-h-q/game/001-chase-h-q-d058a3be5a.zip",
                        "Chase HQ - Side 2.tzx",
                        "chase-h-q-side2.tzx",
                    ),
                    "tzx",
                    "128k",
                    "Ocean Software Side 2 (TZX)",
                ),
            ],
        },
        {
            "title": "Cybernoid",
            "details": "Hewson Consultants (1988). Cover decoded from original 6912 B .scr loading screen.",
            "collections": ["Arcade"],
            "cover": load_cover_image(MEDIA_ROOT / "cybernoid/screenshots/079-cybernoid-7cd65f856a.scr"),
            "releases": [
                (
                    *extract_zip_member(
                        "cybernoid/game/079-cybernoid-5e614797c0.zip",
                        "CYB1_128.TAP",
                        "cybernoid-128k.tap",
                    ),
                    "tap",
                    "128k",
                    "Hewson 128K (TAP)",
                ),
                (
                    *extract_zip_member(
                        "cybernoid/game/079-cybernoid-58ec98af83.zip",
                        "CYBERN1.TAP",
                        "cybernoid-48k.tap",
                    ),
                    "tap",
                    "48k",
                    "Hewson 48K (TAP)",
                ),
                (
                    *extract_zip_member(
                        "cybernoid/game/079-cybernoid-191ecb4713.zip",
                        "Cybernoid.tzx",
                        "cybernoid.tzx",
                    ),
                    "tzx",
                    "48k",
                    "Hewson Original (TZX)",
                ),
            ],
        },
        {
            "title": "Diag 128K AY",
            "details": "Clean-room 128K SNA test: bank-3 0xC000 execution, 0x7FFD bank-1/3 check, cyan border, AY R0/R1/R7/R8 tone.",
            "collections": ["Diag"],
            "cover": render_synthetic_cover(
                "DIAG 128K", "AY + BANK 3", "128K SNA", (0x48, 0xBB, 0xCE), (16, 30, 42), fonts
            ),
            "releases": [
                (
                    *write_raw_media(diag128_bytes, "diag-128k-ay.sna"),
                    "sna",
                    "128k",
                    "Clean-room 128K AY/Bank SNA (131,103 B)",
                ),
            ],
        },
        {
            "title": "Diag 48K Border",
            "details": "Clean-room 48K SNA test: SP=0xFF40 RETN to 0x8000, 0x5800 attribute bars, red/cyan border stripes.",
            "collections": ["Diag"],
            "cover": render_synthetic_cover(
                "DIAG 48K", "BORDER/ATTR", "48K SNA", (0xEF, 0xD3, 0x47), (42, 22, 18), fonts
            ),
            "releases": [
                (
                    *write_raw_media(diag48_bytes, "diag-48k-border.sna"),
                    "sna",
                    "48k",
                    "Clean-room 48K Border/Attr SNA (49,179 B)",
                ),
            ],
        },
        {
            "title": "F-16 Combat Pilot",
            "details": "Digital Integration (1989). Combat flight simulator.",
            "collections": ["Simulation"],
            "cover": load_cover_image(MEDIA_ROOT / "f-16-combat-pilot/picture/054-f-16-combat-pilot-e03b50242d.jpg"),
            "releases": [
                (
                    *extract_zip_member(
                        "f-16-combat-pilot/game/054-f-16-combat-pilot-13d6171ba0.zip",
                        "F-16 Combat Pilot.tzx",
                        "f-16-combat-pilot.tzx",
                    ),
                    "tzx",
                    "128k",
                    "Digital Integration (TZX)",
                ),
                (
                    *extract_zip_member(
                        "f-16-combat-pilot/game/054-f-16-combat-pilot-02397c381d.zip",
                        "F_16.TAP",
                        "f-16-combat-pilot.tap",
                    ),
                    "tap",
                    "48k",
                    "Digital Integration (TAP)",
                ),
                (
                    *extract_zip_member(
                        "f-16-combat-pilot/game/054-f-16-combat-pilot-b7cf297066.zip",
                        "F16 - Combat Pilot (System 4).tzx",
                        "f-16-combat-pilot-sys4.tzx",
                    ),
                    "tzx",
                    "48k",
                    "System 4 Re-release (TZX)",
                ),
            ],
        },
        {
            "title": "Jack the Nipper",
            "details": "Gremlin Graphics (1986). 48K arcade adventure.",
            "collections": ["Arcade"],
            "cover": load_cover_image(MEDIA_ROOT / "jack-the-nipper/cover/JackTheNipper1.jpg"),
            "releases": [
                (
                    *extract_zip_member(
                        "jack-the-nipper/game/jackthenipper1.zip",
                        "JACKNIPP.TZX",
                        "jack-the-nipper.tzx",
                    ),
                    "tzx",
                    "48k",
                    "Gremlin Graphics (TZX)",
                ),
            ],
        },
        {
            "title": "Lotus Esprit Turbo Challenge",
            "details": "Gremlin Graphics (1990). 128K split-screen arcade racer.",
            "collections": ["Racing"],
            "cover": load_cover_image(
                MEDIA_ROOT / "lotus-esprit-turbo-challenge/cover/LotusEspritTurboChallenge.jpg"
            ),
            "releases": [
                (
                    *extract_zip_member(
                        "lotus-esprit-turbo-challenge/game/lotusespritturbochallenge.zip",
                        "LOTUS128.TAP",
                        "lotus-esprit-turbo-challenge-128k.tap",
                    ),
                    "tap",
                    "128k",
                    "Gremlin Graphics 128K (TAP)",
                ),
            ],
        },
        {
            "title": "Space Crusade",
            "details": "Gremlin Graphics (1992). 128K tactical squad strategy (.z80 snapshot).",
            "collections": ["Strategy"],
            "cover": load_cover_image(MEDIA_ROOT / "space-crusade/cover/SpaceCrusade.jpg"),
            "releases": [
                (
                    *extract_zip_member(
                        "space-crusade/game/spacecrusade.zip",
                        "SPCECRSD.Z80",
                        "space-crusade.z80",
                    ),
                    "z80",
                    "128k",
                    "Gremlin Graphics 128K (Z80)",
                ),
            ],
        },
    ]

    # Sort deterministically by catalog sort_alias so A-Z jump table aligns cleanly.
    entries.sort(key=lambda item: sort_alias(item["title"]))

    tiles_v11 = []
    games_manifest = []
    sheet = Image.new("RGB", (3 * 92 + 12, 3 * 116 + 12), (16, 16, 16))

    for idx, item in enumerate(entries):
        tw, th, pal672, pix = quantize_cover_image(item["cover"])
        tiles_v11.append((tw, th, pal672, pix))

        # Render cover preview tile onto cover-sheet.png
        tile_im = Image.new("RGB", (tw, th))
        tpx = tile_im.load()
        for py in range(th):
            for px in range(tw):
                cidx = pix[py * tw + px] - 32
                tpx[px, py] = (
                    pal672[cidx * 3],
                    pal672[cidx * 3 + 1],
                    pal672[cidx * 3 + 2],
                )
        col = idx % 3
        row = idx // 3
        sheet.paste(tile_im, (12 + col * 92 + (80 - tw) // 2, 12 + row * 116 + (104 - th) // 2))

        mask = 0
        for cname in item["collections"]:
            mask |= COLL_BIT[cname]

        releases_manifest = []
        for rel_path, sha, _nbytes, fmt, model, label in item["releases"]:
            releases_manifest.append(
                {
                    "path": rel_path,
                    "format": fmt,
                    "model": model,
                    "label": label,
                    "sha256": sha,
                }
            )

        games_manifest.append(
            {
                "id": str(uuid.uuid5(NAMESPACE_UUID, item["title"])),
                "title": item["title"],
                "details": item["details"],
                "releases": releases_manifest,
                "defaultRelease": 0,
                "collectionMask": mask,
                "coverTile": idx,
            }
        )

    manifest = {
        "schemaVersion": 1,
        "generation": 2,
        "collections": COLLECTIONS,
        "games": games_manifest,
    }

    art_blob = encode_artwork_v11(ui_base_palette_768(), tiles_v11)
    index_blob = compile_catalog(manifest, OUT_ROOT, allow_fixtures=False, artwork=art_blob, minor=1)
    decoded_cat = decode_catalog(index_blob)
    decoded_art = decode_artwork(art_blob, decoded_cat)

    (CORE_ASSETS_OUT / "index.bin").write_bytes(index_blob)
    (CORE_ASSETS_OUT / "artwork.bin").write_bytes(art_blob)
    (OUT_ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    sheet.save(OUT_ROOT / "cover-sheet.png")

    pub = {
        "schemaVersion": 1,
        "generation": manifest["generation"],
        "formatVersion": "1.1",
        "games": len(decoded_cat["games"]),
        "releases": len(decoded_cat["releases"]),
        "collections": decoded_cat.get("collections", {}),
        "artwork": {
            "version": decoded_art["version"],
            "tiles": decoded_art["tiles"],
            "tileStride": decoded_art["tileStride"],
        },
        "files": {
            "index.bin": {
                "bytes": len(index_blob),
                "sha256": hashlib.sha256(index_blob).hexdigest(),
            },
            "artwork.bin": {
                "bytes": len(art_blob),
                "sha256": hashlib.sha256(art_blob).hexdigest(),
            },
        },
    }
    (OUT_ROOT / "publication.json").write_text(json.dumps(pub, indent=2) + "\n")
    print(json.dumps(pub, indent=2))


if __name__ == "__main__":
    main()
