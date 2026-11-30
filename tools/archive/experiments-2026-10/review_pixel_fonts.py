"""Measure Geist's outline grid and compare native pixel-font candidates.

Requires Pillow and FontTools. Sources are pinned under moodboard/font-candidates.
Run with PYTHONPATH pointing to a temporary FontTools installation if necessary.
"""
import hashlib
import json
from collections import Counter
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, __version__ as PILLOW_VERSION
from fontTools.ttLib import TTFont
from font_atlas import (ROOT, FONT, HEADER, GLYPH, CODEPOINTS, CRC, bake, decode,
                        cmap_codepoints, draw_text, pack_bitmap)

from pixel_font_sources import read_bdf, pack_bdf, exact_grid_outline, scale_atlas

OUT = ROOT/'design/typography/font-review'
SOURCES = ROOT/'moodboard/font-candidates'
DEPARTURE = SOURCES/'departure-mono-1.500/DepartureMono-Regular.otf'
TAMZEN = SOURCES/'tamzen-1.11.6'
SAMPLES = ['SpectrumDeck / My library', 'Manic Miner / Café Espacial',
           '0O 1Il rn m  £ é ñ ç  ↑↓←→', 'A Play  X Details  Y Controls']


def source_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def geist_grid():
    font = TTFont(FONT)
    cmap = font.getBestCmap()
    points = []
    for cp in range(32, 127):
        points.extend(font['glyf'][cmap[cp]].getCoordinates(font['glyf'])[0])
    all_points = [xy for name in set(cmap.values())
                  for xy in font['glyf'][name].getCoordinates(font['glyf'])[0]]
    step_counts = Counter(abs(a-b) for name in set(cmap.values())
        for coordinates in [font['glyf'][name].getCoordinates(font['glyf'])[0]]
        for (x,y),(xx,yy) in zip(coordinates, coordinates[1:])
        for a,b in [(x,xx),(y,yy)] if a != b)
    upm = font['head'].unitsPerEm
    return {'unitsPerEm': upm, 'dominantStepUnits': step_counts.most_common(1)[0][0],
        'dominantStepCount': step_counts.most_common(1)[0][1],
        'topOutlineSteps': step_counts.most_common(8),
        'asciiPoints': len(points), 'asciiOff38UnitGrid': sum(x%38 != 0 or y%38 != 0 for x,y in points),
        'allPoints': len(all_points), 'allOff38UnitGrid': sum(x%38 != 0 or y%38 != 0 for x,y in all_points),
        'nativePpem': upm/38, 'nativeCapHeight': 722/38,
        'note': 'Dominant grid, not a universal guarantee: some accented/extended outlines are off-grid.',
        'sizeStepPixels': {str(s): s*38/upm for s in (9,10,12,14,18,20,24,26,upm/38,27,28,32,upm/19)}}


def raw_outline(path, size, value, mode='1'):
    font = ImageFont.truetype(str(path), size)
    image = Image.new(mode, (320,54))
    d = ImageDraw.Draw(image)
    d.text((6,32),value,font=font,fill=255 if mode=='L' else 1,anchor='ls')
    return image, {'width':font.getlength(value), 'metrics':font.getmetrics(),
                   'fractionalPixels':sum(0<v<255 for v in image.get_flattened_data()) if mode=='L' else 0}


def font_ladder(path, sizes, output):
    sheet = Image.new('RGB',(1312,len(sizes)*132),'#f5f3e8')
    d = ImageDraw.Draw(sheet)
    report = []
    for i,size in enumerate(sizes):
        aa, metrics = raw_outline(path,size,'Qé 0O 1Il rn m A Play', 'L')
        mono, _ = raw_outline(path,size,'Qé 0O 1Il rn m A Play')
        metrics['size'] = size
        report.append(metrics)
        d.text((8,i*132+4),f'{size:.3f}px | AA reference left / direct mono right | 2x inspection',fill='#101010')
        for x,img in [(8,aa),(672,mono)]:
            rgb = Image.new('RGB',img.size,'#101010')
            rgb.paste('#f5f3e8',(0,0,*img.size),img)
            sheet.paste(rgb.resize((640,108),Image.Resampling.NEAREST),(x,i*132+24))
    sheet.save(output)
    return report


def ui_screen(fonts, name):
    image = Image.new('RGB',(320,240),'#101010')
    draw = ImageDraw.Draw(image)
    heading,body,title,helper = [fonts[k] for k in ('heading','body','title','helper')]
    draw_text(image, heading,(12,30),'SpectrumDeck','#d92027')
    draw_text(image, helper,(12,47),'All games / 20 test titles','#f5f3e8')
    draw.rectangle((12,64,91,167),outline='#f5f3e8')
    draw.rectangle((16,68,87,83),fill='#d92027')
    draw.polygon([(18,157),(52,89),(86,157)],fill='#d92027')
    draw_text(image, helper,(18,163),'TEST','#f5f3e8')
    titles=['Orbit Station','Paper Pilot','Midnight Circuit','Crystal Cavern','Café Espacial']
    def width(value):
        return sum(title['glyphs'].get(ord(c),title['glyphs'][0xfffd])[1] for c in value)
    for i,value in enumerate(titles):
        if i==0:
            draw.rectangle((108,61,307,87),fill='#f5f3e8')
        if width(value)>182:
            while value and width(value+'...')>182: value=value[:-1]
            value+='...'
        draw_text(image,title,(115,80+i*28),value,'#101010' if i==0 else '#f5f3e8')
    draw_text(image,helper,(12,187),'Test only','#f5f3e8')
    draw_text(image,helper,(12,204),'No Play','#f5f3e8')
    draw.line((12,211,307,211),fill='#f5f3e8')
    draw_text(image,helper,(12,230),'A Play  X Details  Y Controls','#f5f3e8')
    image.save(OUT/f'{name}-native.png')
    image.resize((960,720),Image.Resampling.NEAREST).save(OUT/f'{name}-preview.png')
    return image


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    grid = geist_grid()
    ladder = font_ladder(FONT,(9,10,12,14,18,20,24,26,1000/38,27,28,32),OUT/'geist-size-ladder.png')
    candidates = {}
    provenance = []
    def save(name,data,path,missing):
        (OUT/f'{name}.bin').write_bytes(data)
        atlas = decode(data)
        candidates[name] = atlas
        provenance.append({'name':name,'source':str(path.relative_to(ROOT)),
            'sourceSHA256':source_hash(path),'binarySHA256':hashlib.sha256(data).hexdigest(),
            'bytes':len(data),'size':atlas['size'],'lineHeight':atlas['lineHeight'],
            'missingCodepoints':missing})
    departure_support = cmap_codepoints(DEPARTURE)
    for size in (11,22):
        data,_=bake(size,departure_support,DEPARTURE)
        save(f'departure-{size}',data,DEPARTURE,[cp for cp in CODEPOINTS if cp not in departure_support])
    grid_departure=exact_grid_outline(DEPARTURE,50,11)
    for size,atlas in [(11,grid_departure),(22,scale_atlas(grid_departure,2))]:
        data,_=pack_bdf(atlas)
        save(f'departure-{size}-grid',data,DEPARTURE,[cp for cp in CODEPOINTS if cp not in departure_support])
    for face in ('Tamzen5x9r','Tamzen6x12r','Tamzen7x14r','Tamzen7x14b','Tamzen10x20b'):
        path = TAMZEN/'bdf'/f'{face}.bdf'
        bdf=read_bdf(path)
        data,_=pack_bdf(bdf)
        save(face,data,path,[cp for cp in CODEPOINTS if cp not in bdf['glyphs']])
    for size in (10,14,18,26):
        data,_=bake(size,cmap_codepoints(FONT))
        save(f'geist-{size}',data,FONT,[cp for cp in CODEPOINTS if cp not in cmap_codepoints(FONT)])
    # Compare 2x raster of native glyphs against separate outline raster at 2x ppem.
    departure_checks=[]
    for cp in CODEPOINTS:
        base=candidates['departure-11']['glyphs'][cp]
        big=candidates['departure-22']['glyphs'][cp]
        if base[0].width and base[0].height:
            expected=base[0].resize((base[0].width*2,base[0].height*2),Image.Resampling.NEAREST)
            departure_checks.append({'cp':cp,'exact':expected.size==big[0].size and expected.tobytes()==big[0].tobytes()
                and tuple(x*2 for x in base[1:])==big[1:]})
    configs={
        'geist-old':{'heading':'geist-18','body':'geist-14','title':'geist-14','helper':'geist-10'},
        'departure':{'heading':'departure-22-grid','body':'departure-11-grid','title':'departure-11-grid','helper':'departure-11-grid'},
        'tamzen':{'heading':'Tamzen10x20b','body':'Tamzen6x12r','title':'Tamzen7x14b','helper':'Tamzen6x12r'}}
    screens={name:ui_screen({k:candidates[v] for k,v in config.items()},name) for name,config in configs.items()}
    comparison=Image.new('RGB',(3*656,512),'#f5f3e8')
    d=ImageDraw.Draw(comparison)
    for i,(name,screen) in enumerate(screens.items()):
        d.text((i*656+8,8),name+' / 320x240 at 2x nearest-neighbour',fill='#101010')
        comparison.paste(screen.resize((640,480),Image.Resampling.NEAREST),(i*656+8,28))
    comparison.save(OUT/'library-comparison.png')
    specimens = Image.new('RGB',(3*656,800),'#f5f3e8')
    draw=ImageDraw.Draw(specimens)
    for i,(label,names) in enumerate([
        ('Geist old sizes',('geist-10','geist-14','geist-18','geist-26')),
        ('Departure exact grid',('departure-11-grid','departure-22-grid')),
        ('Tamzen native',('Tamzen5x9r','Tamzen6x12r','Tamzen7x14r','Tamzen7x14b','Tamzen10x20b'))]):
        draw.text((i*656+8,8),label,fill='#101010')
        y=28
        for name in names:
            atlas=candidates[name]
            height=max(46,atlas['ascent']+atlas['lineHeight']+atlas['descent'])
            strip=Image.new('RGB',(320,height),'#101010')
            draw_text(strip,atlas,(4,atlas['ascent']),f"{atlas['size']}px Café 0O 1Il rn m",'#f5f3e8')
            draw_text(strip,atlas,(4,atlas['ascent']+atlas['lineHeight']),'Qé ñ ç £ ↑↓←→','#f5f3e8')
            specimens.paste(strip.resize((640,height*2),Image.Resampling.NEAREST),(i*656+8,y));y+=height*2+8
    specimens.save(OUT/'font-comparison.png')
    ambiguous={name:{pair:a['glyphs'][ord(pair[0])][0].tobytes()==a['glyphs'][ord(pair[1])][0].tobytes()
               and a['glyphs'][ord(pair[0])][0].size==a['glyphs'][ord(pair[1])][0].size
               for pair in ('0O','1I','Il')} for name,a in candidates.items()}
    report={'pillowVersion':PILLOW_VERSION,'geist':grid,'geistLadder':ladder,
        'sources':provenance,'departureDoubleRaster':{'tested':len(departure_checks),
        'exact':sum(c['exact'] for c in departure_checks),'exceptions':[c['cp'] for c in departure_checks if not c['exact']]},
        'screenFonts':configs,'identicalAmbiguousPairs':ambiguous,
        'departureGridRaster':'Native 50-unit outline cells mapped to one pixel; heading pre-baked exact 2x; no hinting.',
        'qualification':'Host comparison only; physical Pocket reading test remains open.'}
    (OUT/'measurements.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'grid':grid,'departureDoubleRaster':report['departureDoubleRaster'],
        'candidates':[{k:c[k] for k in ('name','bytes','missingCodepoints')} for c in provenance]}))


if __name__=='__main__': main()
