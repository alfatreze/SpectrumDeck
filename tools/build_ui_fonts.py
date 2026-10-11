"""Build the accepted Tamzen UI + Departure Mono wordmark asset package.

Needs Pillow and FontTools. Also creates distinct editable Tamzen outline families
from their native BDF pixels so separate strikes cannot collide in font pickers.
"""
import hashlib
import json
from pathlib import Path
from PIL import Image
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from font_atlas import ROOT, CODEPOINTS, decode, draw_text
from pixel_font_sources import read_bdf, pack_bdf, exact_grid_outline, scale_atlas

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


def main():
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
    manifest={'version':1,'selection':'Tamzen small UI; Departure Mono SpectrumDeck wordmark',
        'qualification':'Accepted font choice; physical Pocket readability still requires validation',
        'bitOrder':'LSB first; bit 0 is leftmost','files':files,'roles':roles,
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
