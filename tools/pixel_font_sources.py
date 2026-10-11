"""Native bitmap and rectilinear-outline readers for packed pixel fonts."""
import math
from PIL import Image
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from font_atlas import CODEPOINTS, HEADER, GLYPH, CRC, pack_bitmap

def read_bdf(path):
    lines = path.read_text().splitlines()
    ascent = int(next(l.split()[1] for l in lines if l.startswith('FONT_ASCENT ')))
    descent = int(next(l.split()[1] for l in lines if l.startswith('FONT_DESCENT ')))
    glyphs = {}
    i = 0
    while i < len(lines):
        if not lines[i].startswith('STARTCHAR '):
            i += 1
            continue
        i += 1
        properties = {}
        while lines[i] != 'BITMAP':
            key, *values = lines[i].split()
            properties[key] = values
            i += 1
        i += 1
        rows = []
        while lines[i] != 'ENDCHAR':
            rows.append(lines[i]); i += 1
        cp = int(properties['ENCODING'][0])
        width, height, x, y = map(int, properties['BBX'])
        advance = int(properties['DWIDTH'][0])
        image = Image.new('1', (width,height))
        for yy, row in enumerate(rows):
            value = int(row, 16)
            bits = len(row)*4
            for xx in range(width):
                image.putpixel((xx,yy), (value >> (bits-1-xx)) & 1)
        glyphs[cp] = (image, advance, x, -y-height)
    return {'size': ascent+descent, 'lineHeight': ascent+descent,
            'ascent': ascent, 'descent': descent, 'glyphs': glyphs}


def pack_bdf(atlas):
    records, bitmap, metrics = [], bytearray(), []
    for cp in CODEPOINTS:
        source = cp if cp in atlas['glyphs'] else ord('?')
        image, advance, bx, by = atlas['glyphs'][source]
        pixels = pack_bitmap(image)
        stride = (image.width+7)//8
        records.append(GLYPH.pack(cp,len(bitmap),len(pixels),image.width,image.height,advance,bx,by,stride))
        metrics.append({'codepoint':cp,'sourceCodepoint':source})
        bitmap.extend(pixels)
    payload = b''.join(records)+bitmap
    fields = [b'SDEKFNT1',1,0,atlas['size'],atlas['lineHeight'],atlas['ascent'],atlas['descent'],
              len(records),48,48+len(records)*24,48+len(payload),CRC(payload),0,0]
    fields[-2] = CRC(HEADER.pack(*fields))
    return HEADER.pack(*fields)+payload, metrics


def exact_grid_outline(path, grid, nominal_size):
    """Rasterize axis-aligned grid outlines at pixel centres, without font hinting.

    Nonzero winding preserves holes; coordinates must already fit this pixel grid.
    This intentionally supports rectilinear pixel fonts, not general outline fonts.
    """
    font = TTFont(path)
    cmap, glyphset = font.getBestCmap(), font.getGlyphSet()
    glyphs = {}
    for cp in CODEPOINTS:
        source = cp if cp in cmap else ord('?')
        pen = DecomposingRecordingPen(glyphset)
        glyphset[cmap[source]].draw(pen)
        contours, current = [], []
        for command,args in pen.value:
            if command in ('moveTo','lineTo'):
                for x,y in args:
                    if abs(x/grid-round(x/grid))>1e-7 or abs(y/grid-round(y/grid))>1e-7:
                        raise ValueError(f'Off-grid outline: U+{source:04X} at {(x,y)}')
                    current.append((round(x/grid),round(y/grid)))
            elif command == 'closePath':
                contours.append(current); current=[]
            else:
                raise ValueError(f'Unsupported outline command: {command}')
        advance=font['hmtx'][cmap[source]][0]/grid
        if advance != round(advance):
            raise ValueError('Non-integer advance on selected grid')
        points=[p for contour in contours for p in contour]
        if points:
            left,right=min(x for x,y in points),max(x for x,y in points)
            bottom,top=min(y for x,y in points),max(y for x,y in points)
            image=Image.new('1',(right-left,top-bottom))
            for yy in range(image.height):
                y=top-yy-0.5
                for xx in range(image.width):
                    x=left+xx+0.5
                    winding=0
                    for contour in contours:
                        for (x1,y1),(x2,y2) in zip(contour,contour[1:]+contour[:1]):
                            if y1<=y<y2 or y2<=y<y1:
                                crossing=x1+(y-y1)*(x2-x1)/(y2-y1)
                                if crossing>x: winding += 1 if y2>y1 else -1
                    image.putpixel((xx,yy),bool(winding))
            glyphs[cp]=(image,round(advance),left,-top)
        else:
            glyphs[cp]=(Image.new('1',(0,0)),round(advance),0,0)
    ascent=math.ceil(font['hhea'].ascent/grid)
    descent=math.ceil(-font['hhea'].descent/grid)
    return {'size':nominal_size,'ascent':ascent,'descent':descent,
            'lineHeight':ascent+descent,'glyphs':glyphs}


def scale_atlas(atlas, factor):
    return {**atlas,'size':atlas['size']*factor,'ascent':atlas['ascent']*factor,
        'descent':atlas['descent']*factor,'lineHeight':atlas['lineHeight']*factor,
        'glyphs':{cp:(image.resize((image.width*factor,image.height*factor),Image.Resampling.NEAREST),
            advance*factor,bx*factor,by*factor) for cp,(image,advance,bx,by) in atlas['glyphs'].items()}}
