"""Build the accepted Tamzen UI + Departure Mono wordmark asset package.

Needs Pillow and FontTools. Also creates distinct editable Tamzen outline families
from their native BDF pixels so separate strikes cannot collide in font pickers.
"""
import hashlib
import json
import struct
from pathlib import Path
from PIL import Image
try:
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    HAS_FONTTOOLS = True
except ModuleNotFoundError:
    FontBuilder = None
    TTGlyphPen = None
    HAS_FONTTOOLS = False
from font_atlas import ROOT, CODEPOINTS, decode, draw_text, pack_bitmap
if HAS_FONTTOOLS:
    from pixel_font_sources import read_bdf, pack_bdf, exact_grid_outline, scale_atlas

SPRITE_HEADER = struct.Struct('<8s4H')
CORE_M2_STRIKES = (
    'tamzen-12-regular.bin',
    'tamzen-12-bold.bin',
    'tamzen-14-bold.bin',
    'tamzen-20-bold.bin',
)

SOURCES = ROOT/'moodboard/font-candidates'
OUT = ROOT/'assets/fonts/spectrumdeck-v1'
EDITABLE = ROOT/'design/typography/editable-fonts'
FACES = {
    'tamzen-9-regular': 'Tamzen5x9r',
    'tamzen-12-regular': 'Tamzen6x12r',
    'tamzen-12-bold': 'Tamzen6x12b',
    'tamzen-14-regular': 'Tamzen7x14r',
    'tamzen-14-bold': 'Tamzen7x14b',
    'tamzen-20-bold': 'Tamzen10x20b',
}
ROLES = {
    'wordmark': ('departure-22', 22, 28),
    'heading': ('tamzen-20-bold', 20, 24),
    'title': ('tamzen-14-bold', 14, 18),
    'body': ('tamzen-12-regular', 12, 16),
    'body-bold': ('tamzen-12-bold', 12, 16),
    'hint': ('tamzen-12-regular', 12, 14),
    'micro': ('tamzen-9-regular', 9, 12),
    'native': ('tamzen-12-regular', 12, 14),
    'body-large': ('tamzen-14-regular', 14, 18),
}


def add_ui_arrows(atlas):
    """Original five-cell directional icons, separate from Tamzen's source glyphs."""
    glyphs=dict(atlas['glyphs'])
    advance=glyphs[ord('H')][1]
    scale=max(1,advance//5)
    right=Image.new('1',(5,5))
    for y,row in enumerate(('00100','00010','11111','00010','00100')):
        for x,value in enumerate(row):right.putpixel((x,y),value=='1')
    for cp,rotation in [(0x2192,0),(0x2191,90),(0x2190,180),(0x2193,270)]:
        bitmap=right.rotate(rotation).resize((5*scale,5*scale),Image.Resampling.NEAREST)
        glyphs[cp]=(bitmap,advance,(advance-bitmap.width)//2,-bitmap.height)
    return {**atlas,'glyphs':glyphs}


def editable_tamzen(atlas, family, style, output):
    """Trace original lit cells into outlines without redrawing the glyphs."""
    if not HAS_FONTTOOLS:
        return
    glyphs, advances, cmap = {}, {}, {}
    points_per_pixel = 100
    names = ['.notdef']+[f'u{cp:06X}' for cp in sorted(atlas['glyphs'])]
    for name in names:
        cp = int(name[1:],16) if name!='.notdef' else ord('?')
        image,advance,bx,by = atlas['glyphs'][cp]
        pen = TTGlyphPen(None)
        for y in range(image.height):
            x = 0
            while x < image.width:
                if not image.getpixel((x,y)):
                    x += 1; continue
                start=x
                while x<image.width and image.getpixel((x,y)): x+=1
                x0,x1=(bx+start)*100,(bx+x)*100
                y0,y1=(-by-y-1)*100,(-by-y)*100
                pen.moveTo((x0,y0));pen.lineTo((x0,y1));pen.lineTo((x1,y1));pen.lineTo((x1,y0));pen.closePath()
        glyph = pen.glyph()
        glyph.recalcBounds(None)
        glyphs[name]=glyph
        advances[name]=(advance*points_per_pixel,getattr(glyph,'xMin',0))
        if name!='.notdef': cmap[cp]=name
    builder = FontBuilder(atlas['size']*points_per_pixel,isTTF=True)
    builder.setupGlyphOrder(names)
    builder.setupCharacterMap(cmap)
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics(advances)
    builder.setupHorizontalHeader(ascent=atlas['ascent']*100,descent=-atlas['descent']*100)
    builder.setupNameTable({'familyName':family,'styleName':style,
        'uniqueFontIdentifier':f'SpectrumDeck-{family}-{style}-1.0',
        'fullName':family+' '+style,'psName':family.replace(' ','')+'-'+style,
        'version':'Version 1.000',
        'copyright':'Source: Tamsyn © Scott Fial; Tamzen © Suraj N. Kurapati. SpectrumDeck outline conversion; supplied source licence retained.'})
    builder.setupOS2(sTypoAscender=atlas['ascent']*100,sTypoDescender=-atlas['descent']*100,
        sTypoLineGap=0,usWinAscent=atlas['ascent']*100,usWinDescent=atlas['descent']*100,
        fsSelection=0x20 if style=='Bold' else 0x40,usWeightClass=700 if style=='Bold' else 400)
    builder.setupPost()
    builder.setupMaxp()
    # Fixed timestamps for byte-identical regeneration (OpenType Mac epoch).
    builder.font['head'].created=builder.font['head'].modified=3853440000
    builder.font['head'].macStyle=1 if style=='Bold' else 0
    builder.font.recalcTimestamp=False
    builder.save(output)


def build_wordmark_sprite(departure_atlas, word='SpectrumDeck'):
    """Bake static wordmark into an LSB-first 1-bit sprite (ADR-007) for ROM/staging."""
    canvas = Image.new('1', (256, 40), 0)
    draw_text(canvas, departure_atlas, (0, departure_atlas['ascent']), word, 1)
    bbox = canvas.getbbox()
    assert bbox is not None, 'wordmark rendered empty'
    cropped = canvas.crop(bbox)
    bitmap = pack_bitmap(cropped)
    stride = (cropped.width + 7) // 8
    header = SPRITE_HEADER.pack(b'SDEKSPR1', cropped.width, cropped.height, stride, 0)
    blob = header + bitmap
    assert len(blob) <= 600, f'wordmark sprite exceeded 600 B budget: {len(blob)}'

    out_bin = OUT / 'wordmark-sprite.bin'
    out_bin.write_bytes(blob)

    bytes_hex = ', '.join(f'0x{b:02X}' for b in bitmap)
    c_header = (
        '/* Auto-generated by tools/build_ui_fonts.py — do not edit manually. */\n'
        '#ifndef SPECTRUMDECK_WORDMARK_SPRITE_H\n'
        '#define SPECTRUMDECK_WORDMARK_SPRITE_H\n'
        '#include <stdint.h>\n\n'
        f'#define SD_WORDMARK_W {cropped.width}u\n'
        f'#define SD_WORDMARK_H {cropped.height}u\n'
        f'#define SD_WORDMARK_STRIDE {stride}u\n'
        f'#define SD_WORDMARK_BYTES {len(bitmap)}u\n\n'
        f'static const uint8_t sd_wordmark_bitmap[{len(bitmap)}] = {{\n    {bytes_hex}\n}};\n'
        '#endif\n'
    )
    (ROOT / 'src/companion/wordmark_sprite.h').write_text(c_header)
    return {
        'file': out_bin.name,
        'width': cropped.width,
        'height': cropped.height,
        'stride': stride,
        'bytes': len(blob),
        'bitmapBytes': len(bitmap),
        'sha256': hashlib.sha256(blob).hexdigest(),
    }


def main():
    if not HAS_FONTTOOLS:
        manifest = json.loads((OUT / 'manifest.json').read_text())
        for name in list(FACES) + ['departure-22']:
            decode((OUT / f'{name}.bin').read_bytes())
        wordmark_meta = build_wordmark_sprite(decode((OUT / 'departure-22.bin').read_bytes()))
        manifest['coreM2Strikes'] = list(CORE_M2_STRIKES)
        manifest['coreM2TotalBytes'] = sum((OUT / s).stat().st_size for s in CORE_M2_STRIKES)
        manifest['wordmarkSprite'] = wordmark_meta
        (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(json.dumps({'wordmarkSprite': wordmark_meta, 'coreM2TotalBytes': manifest['coreM2TotalBytes']}))
        return

    OUT.mkdir(parents=True,exist_ok=True)
    EDITABLE.mkdir(parents=True,exist_ok=True)
    files={}
    for name,face in FACES.items():
        path=SOURCES/'tamzen-1.11.6/bdf'/f'{face}.bdf'
        source_atlas=read_bdf(path)
        atlas=add_ui_arrows(source_atlas)
        data,_=pack_bdf(atlas)
        font_family='SpectrumDeck Tamzen '+face[6:-1]
        style='Bold' if face.endswith('b') else 'Regular'
        output=EDITABLE/f'{font_family.replace(" ","-")}-{style}.ttf'
        editable_tamzen(atlas,font_family,style,output)
        files[name]={'source':str(path.relative_to(ROOT)),'sourceSHA256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'fontName':{'family':font_family,'style':style},'editableFile':str(output.relative_to(ROOT)),
            'missingSourceCodepoints':[cp for cp in CODEPOINTS if cp not in source_atlas['glyphs']],
            'missingCodepoints':[cp for cp in CODEPOINTS if cp not in atlas['glyphs']],
            'addedUIIcons':[0x2190,0x2191,0x2192,0x2193],
            'rasterizer':'Original BDF pixels; no outline hinting'}
        (OUT/f'{name}.bin').write_bytes(data)
    departure=SOURCES/'departure-mono-1.500/DepartureMono-Regular.otf'
    atlas=scale_atlas(exact_grid_outline(departure,50,11),2)
    data,_=pack_bdf(atlas)
    (OUT/'departure-22.bin').write_bytes(data)
    wordmark_meta = build_wordmark_sprite(decode(data))
    (EDITABLE/'DepartureMono-Regular.otf').write_bytes(departure.read_bytes())
    files['departure-22']={'source':str(departure.relative_to(ROOT)),
        'sourceSHA256':hashlib.sha256(departure.read_bytes()).hexdigest(),
        'fontName':{'family':'Departure Mono','style':'Regular'},
        'editableFile':str((EDITABLE/'DepartureMono-Regular.otf').relative_to(ROOT)),
        'missingCodepoints':[65533],'rasterizer':'Exact 50-unit outline cells at 11 px; offline exact 2x'}
    for name,item in files.items():
        blob=(OUT/f'{name}.bin').read_bytes()
        atlas=decode(blob)
        item.update({'file':name+'.bin','bytes':len(blob),'sha256':hashlib.sha256(blob).hexdigest(),
                     'size':atlas['size'],'nativeLineHeight':atlas['lineHeight']})
    roles={role:{'asset':name+'.bin','size':size,'lineHeight':line,'fontName':files[name]['fontName']}
           for role,(name,size,line) in ROLES.items()}
    core_m2_bytes = sum((OUT / s).stat().st_size for s in CORE_M2_STRIKES)
    manifest={'version':1,'selection':'Tamzen small UI; Departure Mono SpectrumDeck wordmark',
        'qualification':'Accepted font choice; physical Pocket readability still requires validation',
        'bitOrder':'LSB first; bit 0 is leftmost','files':files,'roles':roles,
        'coreM2Strikes': list(CORE_M2_STRIKES),
        'coreM2TotalBytes': core_m2_bytes,
        'wordmarkSprite': wordmark_meta,
        'unsupportedSymbols':'Four original UI arrow glyphs supplement Tamzen; other unsupported text uses visible fallback'}
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    for name,path in [('Tamzen-LICENSE.txt',SOURCES/'tamzen-1.11.6/LICENSE'),
                       ('DepartureMono-OFL.txt',SOURCES/'departure-mono-1.500/LICENSE')]:
        for directory in (OUT,EDITABLE): (directory/name).write_bytes(path.read_bytes())
    sheet=Image.new('RGB',(640,len(ROLES)*92),'#101010')
    for i,(role,config) in enumerate(roles.items()):
        atlas=decode((OUT/config['asset']).read_bytes())
        strip=Image.new('RGB',(320,46),'#101010')
        draw_text(strip,atlas,(6,atlas['ascent']+2),'SpectrumDeck' if role=='wordmark' else f'{role}: Café 0O 1Il', '#f5f3e8')
        draw_text(strip,atlas,(6,atlas['ascent']+config['lineHeight']+2),'' if role=='wordmark' else 'Qé ñ ç £', '#f5f3e8')
        sheet.paste(strip.resize((640,92),Image.Resampling.NEAREST),(0,i*92))
    sheet.save(OUT/'type-proof.png')
    print(json.dumps({'roles':list(roles),'files':len(files),'bytes':sum(f['bytes'] for f in files.values()),
                      'output':str(OUT)}))


if __name__=='__main__':main()
