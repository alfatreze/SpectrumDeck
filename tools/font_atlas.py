"""Bake individually rasterized Geist Pixel Square sizes into LSB-first 1-bit atlases."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from catalog import CRC, require

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / 'moodboard/geist-font/GeistPixel/ttf/GeistPixel-Square.ttf'
HEADER = struct.Struct('<8sHH4H7I')
GLYPH = struct.Struct('<IIIHHHhhH')
SIZES = (9, 10, 12, 14, 18)
# Latin-1 excludes control characters. Original accents are retained in the catalog.
CODEPOINTS = tuple(range(32, 127)) + tuple(range(160, 256)) + (0x2190, 0x2191, 0x2192, 0x2193, 0xfffd)


def cmap_codepoints(path):
    """Read Unicode cmap formats 4/12 to distinguish a real glyph from .notdef."""
    data = path.read_bytes()
    tables = {}
    for i in range(struct.unpack_from('>H', data, 4)[0]):
        tag, _, offset, length = struct.unpack_from('>4sIII', data, 12+i*16)
        tables[tag] = offset
    cmap = tables[b'cmap']
    supported = set()
    for i in range(struct.unpack_from('>H', data, cmap+2)[0]):
        platform, encoding, relative = struct.unpack_from('>HHI', data, cmap+4+i*8)
        if platform != 0 and not (platform == 3 and encoding in (1, 10)):
            continue
        offset = cmap+relative
        fmt = struct.unpack_from('>H', data, offset)[0]
        if fmt == 12:
            groups = struct.unpack_from('>I', data, offset+12)[0]
            for j in range(groups):
                start, end, glyph = struct.unpack_from('>III', data, offset+16+j*12)
                supported.update(cp for cp in CODEPOINTS if start <= cp <= end and glyph+cp-start != 0)
        elif fmt == 4:
            count = struct.unpack_from('>H', data, offset+6)[0]//2
            ends = offset+14
            starts = ends+count*2+2
            deltas = starts+count*2
            ranges = deltas+count*2
            for cp in CODEPOINTS:
                for j in range(count):
                    start = struct.unpack_from('>H', data, starts+j*2)[0]
                    end = struct.unpack_from('>H', data, ends+j*2)[0]
                    if start <= cp <= end:
                        delta = struct.unpack_from('>h', data, deltas+j*2)[0]
                        relative = struct.unpack_from('>H', data, ranges+j*2)[0]
                        glyph = ((cp+delta) & 65535) if relative == 0 else struct.unpack_from(
                            '>H', data, ranges+j*2+relative+(cp-start)*2)[0]
                        if relative and glyph:
                            glyph = (glyph+delta) & 65535
                        if glyph:
                            supported.add(cp)
                        break
    return supported


def pack_bitmap(image):
    stride = (image.width+7)//8
    out = bytearray(stride*image.height)
    for y in range(image.height):
        for x in range(image.width):
            if image.getpixel((x, y)):
                out[y*stride+x//8] |= 1 << (x%8)
    return bytes(out)


def unpack_bitmap(data, width, height, stride):
    image = Image.new('1', (width, height))
    for y in range(height):
        for x in range(width):
            image.putpixel((x, y), bool(data[y*stride+x//8] & (1 << (x%8))))
    return image


def bake(size, supported, font_path=FONT):
    font = ImageFont.truetype(str(font_path), size)
    ascent, descent = font.getmetrics()
    bitmaps, records, metrics = bytearray(), [], []
    for cp in CODEPOINTS:
        source = cp if cp in supported else ord('?')
        left, top, right, bottom = font.getbbox(chr(source), anchor='ls')
        width, height = right-left, bottom-top
        image = Image.new('1', (width, height))
        if width and height:
            ImageDraw.Draw(image).text((-left, -top), chr(source), font=font, fill=1, anchor='ls')
        bitmap = pack_bitmap(image)
        advance = int(font.getlength(chr(source))+0.5)
        stride = (width+7)//8
        offset = len(bitmaps)
        records.append(GLYPH.pack(cp, offset, len(bitmap), width, height, advance, left, top, stride))
        bitmaps.extend(bitmap)
        metrics.append({'codepoint': cp, 'sourceCodepoint': source, 'offset': offset,
                        'bytes': len(bitmap), 'width': width, 'height': height,
                        'advance': advance, 'bearingX': left, 'bearingY': top, 'stride': stride})
    payload = b''.join(records)+bitmaps
    fields = [b'SDEKFNT1', 1, 0, size, ascent+descent, ascent, descent,
              len(records), HEADER.size, HEADER.size+len(records)*GLYPH.size,
              HEADER.size+len(payload), CRC(payload), 0, 0]
    fields[-2] = CRC(HEADER.pack(*fields))
    return HEADER.pack(*fields)+payload, {'size': size, 'lineHeight': ascent+descent,
        'ascent': ascent, 'descent': descent, 'glyphs': metrics}


def decode(data):
    require(len(data) >= HEADER.size, 'short font header')
    magic, major, minor, size, line, ascent, descent, count, ro, bo, total, pc, hc, flags = HEADER.unpack_from(data)
    require((magic, major, minor, flags) == (b'SDEKFNT1', 1, 0, 0), 'unsupported font')
    require(total == len(data) and ro == HEADER.size and bo == ro+count*GLYPH.size
            and bo <= total and line == ascent+descent, 'font section bounds')
    header = bytearray(data[:HEADER.size])
    struct.pack_into('<I', header, 40, 0)
    require(CRC(header) == hc and CRC(data[HEADER.size:]) == pc, 'font CRC mismatch')
    glyphs, previous, next_bitmap = {}, -1, 0
    for i in range(count):
        cp, off, length, width, height, advance, bx, by, stride = GLYPH.unpack_from(data, ro+i*GLYPH.size)
        require(previous < cp <= 0x10ffff and not 0xd800 <= cp <= 0xdfff, 'invalid glyph ordering/codepoint')
        require(stride == (width+7)//8 and length == stride*height and off == next_bitmap
                and bo+off+length <= total, 'glyph bitmap bounds')
        blob = data[bo+off:bo+off+length]
        if width % 8:
            require(all(blob[y*stride+stride-1] >> (width%8) == 0 for y in range(height)), 'nonzero glyph padding')
        glyphs[cp] = (unpack_bitmap(blob, width, height, stride), advance, bx, by)
        previous, next_bitmap = cp, off+length
    require(bo+next_bitmap == total and 0xfffd in glyphs, 'font trailing bytes or missing fallback')
    return {'size': size, 'lineHeight': line, 'ascent': ascent, 'descent': descent, 'glyphs': glyphs}


def draw_text(canvas, atlas, xy, value, color):
    x, baseline = xy
    for char in value:
        bitmap, advance, bx, by = atlas['glyphs'].get(ord(char), atlas['glyphs'][0xfffd])
        if bitmap.width and bitmap.height:
            canvas.paste(color, (x+bx, baseline+by, x+bx+bitmap.width, baseline+by+bitmap.height), bitmap)
        x += advance
    return x


def generate(output):
    output.mkdir(parents=True, exist_ok=True)
    supported = cmap_codepoints(FONT)
    require(ord('?') in supported, 'font lacks fallback source')
    report = {'format': 'SDEKFNT1', 'source': str(FONT.relative_to(ROOT)),
              'sourceSHA256': hashlib.sha256(FONT.read_bytes()).hexdigest(),
              'rasterizer': 'Pillow direct mode 1 / integer advances rounded half up',
              'bitOrder': 'bit 0 is leftmost pixel; row stride ceil(width/8)',
              'fallback': 'U+FFFD; missing source glyphs visibly use question mark',
              'missingSourceCodepoints': [cp for cp in CODEPOINTS if cp not in supported],
              'qualification': 'Host-generated candidate; each size requires Pocket readability review.',
              'sizes': []}
    proof = Image.new('RGB', (640, len(SIZES)*120), '#101010')
    for i, size in enumerate(SIZES):
        data, metrics = bake(size, supported)
        path = output / f'geist-square-{size}.bin'
        path.write_bytes(data)
        metrics.update({'file': path.name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        report['sizes'].append(metrics)
        atlas = decode(data)
        strip = Image.new('RGB', (320, 60), '#101010')
        draw_text(strip, atlas, (6, 4+atlas['ascent']), f'{size}px  SpectrumDeck / Qé ↑↓←→', '#f5f3e8')
        draw_text(strip, atlas, (6, 30+atlas['ascent']), '0O 1Il  £  A Play  X Details', '#f5f3e8')
        proof.paste(strip.resize((640, 120), Image.Resampling.NEAREST), (0, i*120))
    from PIL import __version__
    report['pillowVersion'] = __version__
    (output/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    (output/'OFL.txt').write_bytes((ROOT/'moodboard/geist-font/OFL.txt').read_bytes())
    proof.save(output/'atlas-proof.png')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'assets/fonts/geist-square-v1')
    args = parser.parse_args()
    result = generate(args.output)
    print(json.dumps({'sizes': SIZES, 'missingSourceCodepoints': result['missingSourceCodepoints'],
                      'bytes': sum(s['bytes'] for s in result['sizes'])}))
