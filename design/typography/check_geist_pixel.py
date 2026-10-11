"""Make a native-size monochrome typography proof from the supplied font.

Run with the bundled Python/Pillow runtime. No font installation is required.
This is an atlas qualification aid, not a shipped glyph atlas.
"""
import json
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FONT = ROOT / 'moodboard/geist-font/GeistPixel/ttf/GeistPixel-Square.ttf'
OUT = Path(__file__).parent
SIZES = [9, 10, 12, 14, 16, 18, 20]
SAMPLES = ['Manic Miner / My copy', 'A Play  X Details  Y Controls', 'Q A O P  0O 1Il  ↑ ↓ ← →  £ é']
data = FONT.read_bytes()
tables = {}
for i in range(struct.unpack_from('>H', data, 4)[0]):
    tag, _, offset, length = struct.unpack_from('>4sIII', data, 12 + i * 16)
    tables[tag.decode()] = (offset, length)
report = {
    'source': str(FONT.relative_to(ROOT)),
    'units_per_em': struct.unpack_from('>H', data, tables['head'][0] + 18)[0],
    'hhea_ascent_descent_linegap': struct.unpack_from('>hhh', data, tables['hhea'][0] + 4),
    'embedded_bitmap_tables': [t for t in ('EBDT', 'EBLC', 'CBDT', 'CBLC', 'sbix') if t in tables],
    'sizes': [],
    'qualification': 'Outline font. Each size needs a separately generated and reviewed 1-bit atlas; nearest-neighbour enlargement here is inspection only.'
}
sheet = Image.new('RGB', (1312, 100 + len(SIZES) * 124), '#F5F3E8')
draw = ImageDraw.Draw(sheet)
draw.text((16, 12), 'Geist Pixel Square / native 320px strips shown at 2x nearest-neighbour', fill='#101010')
draw.text((16, 34), 'Left: antialiased outline raster    Right: direct 1-bit raster (Pocket candidate)', fill='#101010')
for i, size in enumerate(SIZES):
    font = ImageFont.truetype(str(FONT), size)
    metrics = {'size': size, 'advance': {s: font.getlength(s) for s in SAMPLES},
               'bbox': {s: font.getbbox(s) for s in SAMPLES}}
    report['sizes'].append(metrics)
    gray = Image.new('L', (320, 48), 245)
    mono = Image.new('1', (320, 48), 1)
    for canvas, colour in [(gray, 16), (mono, 0)]:
        d = ImageDraw.Draw(canvas)
        # Line widths are also recorded for layout checks.
        d.text((3, 2), 'Manic Miner / My copy', font=font, fill=colour, anchor='lt')
        d.text((3, 20), '0O 1Il Qé ↑↓←→', font=font, fill=colour, anchor='lt')
    y = 86 + i * 124
    draw.text((16, y - 18), f'{size}px / mono and AA sampled independently', fill='#101010')
    sheet.paste(gray.convert('RGB').resize((640, 96), Image.Resampling.NEAREST), (16, y))
    sheet.paste(mono.convert('RGB').resize((640, 96), Image.Resampling.NEAREST), (672, y))
sheet.save(OUT / 'geist-pixel-proof.png')
(OUT / 'geist-pixel-metrics.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'proof': str(OUT / 'geist-pixel-proof.png'), 'embedded_bitmap_tables': report['embedded_bitmap_tables'], 'sizes': SIZES}))
