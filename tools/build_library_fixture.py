"""Rebuild the non-playable 20-title SpectrumDeck v1.1 fixture (ADR-006..008)."""
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw

from catalog import (
    compile_catalog,
    decode_artwork,
    decode_catalog,
    encode_artwork_v11,
    quantize_cover_image,
)
from font_atlas import ROOT, decode as decode_font, draw_text

OUT = ROOT / 'fixtures/library-v1'

# Canonical UI 0..11 + reserved zero entries for the 768 B header base palette.
UI_COLORS_RGB = [
    (0x10, 0x10, 0x10),  # 0: ink background
    (0xF5, 0xF3, 0xE8),  # 1: cream paper
    (0xB7, 0xB7, 0xAA),  # 2: muted label
    (0xFF, 0x51, 0x4B),  # 3: SpectrumDeck red
    (0xEF, 0xD3, 0x47),  # 4: yellow chapter rail
    (0x57, 0xB8, 0x79),  # 5: green chapter rail
    (0x48, 0xBB, 0xCE),  # 6: cyan connector
    (0x5D, 0x8F, 0xDB),  # 7: blue chapter rail
    (0x1C, 0x1C, 0x1E),  # 8: elevated dark panel
    (0x3A, 0x3A, 0x3C),  # 9: hairline divider
    (0xD2, 0xCE, 0xC2),  # 10: light divider on paper
    (0x5C, 0x5C, 0x56),  # 11: subtle dark text on paper
]

# Aspect-varied source canvases to exercise non-square cassette/clamshell proportions inside 80x104.
COVER_ASPECTS = [
    (160, 208),  # 80x104
    (144, 208),  # 72x104
    (160, 192),  # 80x96
    (152, 208),  # 76x104
]


def ui_base_palette_768():
    pal = bytearray(768)
    for i, (r, g, b) in enumerate(UI_COLORS_RGB):
        pal[i * 3 : i * 3 + 3] = bytes((r, g, b))
    return bytes(pal)


def render_cover_art(idx, title, fonts):
    sw, sh = COVER_ASPECTS[idx % len(COVER_ASPECTS)]
    im = Image.new('RGB', (sw, sh))
    px = im.load()
    # Deterministic per-cover multi-color backdrop gradient
    base_h = (idx * 37) % 256
    for y in range(sh):
        t = y / max(1, sh - 1)
        for x in range(sw):
            u = x / max(1, sw - 1)
            r = int(28 + ((base_h + 70 * u + 90 * (1 - t)) % 190))
            g = int(24 + (((base_h * 3 + 110 * t + 40 * u)) % 180))
            b = int(36 + (((base_h * 5 + 140 * (1 - u) + 55 * t)) % 195))
            px[x, y] = (r, g, b)

    draw = ImageDraw.Draw(im)
    accent = (
        int(180 + ((idx * 53) % 75)),
        int(110 + ((idx * 97) % 140)),
        int(80 + ((idx * 71) % 170)),
    )
    draw.rectangle((4, 4, sw - 5, sh - 5), outline=(245, 243, 232), width=2)
    draw.rectangle((10, 10, sw - 11, 38), fill=(16, 16, 18))
    draw.rectangle((10, 42, sw - 11, 46), fill=accent)

    # Geometric motif inside cassette window
    cx, cy = sw // 2, (sh // 2) + 12
    draw.ellipse((cx - 38, cy - 38, cx + 38, cy + 38), fill=(24, 24, 30), outline=accent, width=3)
    draw.polygon(
        [(cx, cy - 28), (cx + 28, cy + 20), (cx - 28, cy + 20)],
        fill=accent,
    )
    draw_text(im, fonts['14b'], (16, 30), f'{idx + 1:02d}', (245, 243, 232))
    draw_text(im, fonts['12b'], (46, 29), title[:9].upper(), accent)
    draw.rectangle((10, sh - 28, sw - 11, sh - 10), fill=(16, 16, 18))
    draw_text(im, fonts['12r'], (16, sh - 13), 'FIXTURE TILE', (183, 183, 170))
    return im


def main():
    manifest = json.loads((OUT / 'catalog.json').read_text())
    font_root = ROOT / 'assets/fonts/spectrumdeck-v1'
    fonts = {
        '12r': decode_font((font_root / 'tamzen-12-regular.bin').read_bytes()),
        '12b': decode_font((font_root / 'tamzen-12-bold.bin').read_bytes()),
        '14b': decode_font((font_root / 'tamzen-14-bold.bin').read_bytes()),
    }

    tiles_v11 = []
    sheet = Image.new('RGB', (4 * 92 + 12, 5 * 116 + 12), (16, 16, 16))
    for i, game in enumerate(manifest['games']):
        src = render_cover_art(i, game['title'], fonts)
        tw, th, pal672, pix = quantize_cover_image(src)
        tiles_v11.append((tw, th, pal672, pix))

        # Decode preview tile for cover-sheet.png using per-cover 32..255 palette
        tile_im = Image.new('RGB', (tw, th))
        tpx = tile_im.load()
        for py in range(th):
            for px in range(tw):
                cidx = pix[py * tw + px] - 32
                tpx[px, py] = (
                    pal672[cidx * 3],
                    pal672[cidx * 3 + 1],
                    pal672[cidx * 3 + 2],
                )
        col = i % 4
        row = i // 4
        ox = 12 + col * 92 + (80 - tw) // 2
        oy = 12 + row * 116 + (104 - th) // 2
        sheet.paste(tile_im, (ox, oy))

    ui_pal = ui_base_palette_768()
    art = encode_artwork_v11(ui_pal, tiles_v11)
    index = compile_catalog(manifest, OUT, allow_fixtures=True, artwork=art, minor=1)
    cat = decode_catalog(index)
    decode_artwork(art, cat)

    (OUT / 'artwork.bin').write_bytes(art)
    (OUT / 'index.bin').write_bytes(index)
    sheet.save(OUT / 'cover-sheet.png')

    pub = {
        'schemaVersion': 1,
        'generation': manifest['generation'],
        'formatVersion': '1.1',
        'fixtureOnly': True,
        'games': len(cat['games']),
        'releases': len(cat['releases']),
        'collections': cat.get('collections', {}),
        'files': {
            'index.bin': {
                'bytes': len(index),
                'sha256': hashlib.sha256(index).hexdigest(),
            },
            'artwork.bin': {
                'bytes': len(art),
                'sha256': hashlib.sha256(art).hexdigest(),
            },
        },
    }
    (OUT / 'publication.json').write_text(json.dumps(pub, indent=2) + '\n')
    print(json.dumps(pub, indent=2))


if __name__ == '__main__':
    main()
