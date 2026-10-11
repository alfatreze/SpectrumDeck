"""Rebuild an original, non-playable 20-title SpectrumDeck renderer fixture."""
import hashlib
import json
import uuid
from pathlib import Path
from PIL import Image, ImageDraw

from catalog import compile_catalog, decode_catalog, decode_artwork, encode_artwork
from font_atlas import ROOT, decode, draw_text

OUT = ROOT/'fixtures/library-v1'
NAMESPACE = uuid.UUID('1f4b1fdd-4809-46b3-a046-a9eff9b313b9')
TITLES = ['Orbit Station', 'Paper Pilot', 'Midnight Circuit', 'Crystal Cavern',
          'Signal Lost', 'Red Horizon', 'The Last Lighthouse', 'Copper Valley',
          'Pocket Patrol', 'Solar Courier', 'Blue Shift', 'Clockwork Castle',
          'Ocean Relay', 'Vector Garden', 'Moon Harbour', 'Silent Arcade',
          'Glass Mountain', 'Café Espacial', 'A Very Long Journey Beyond the Spectrum',
          'Unknown File 020']
COLORS = ['#101010', '#f5f3e8', '#d92027', '#1678be', '#f1cd28', '#25965c']


def fit_text(atlas, value, width):
    def measure(s):
        return sum(atlas['glyphs'].get(ord(c), atlas['glyphs'][0xfffd])[1] for c in s)
    if measure(value) <= width:
        return value
    while value and measure(value+'...') > width:
        value = value[:-1]
    return value+'...'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    media = OUT/'fixture-media'
    media.mkdir(exist_ok=True)
    font_root = ROOT/'assets/fonts/spectrumdeck-v1'
    font_manifest = json.loads((font_root/'manifest.json').read_text())
    fonts = {role:decode((font_root/config['asset']).read_bytes())
             for role,config in font_manifest['roles'].items()}
    palette = bytearray(768)
    for i, color in enumerate(COLORS):
        rgb = bytes.fromhex(color[1:])
        palette[i*3:i*3+3] = rgb
        palette[(32+i)*3:(32+i)*3+3] = rgb
    covers, games = [], []
    for i, title in enumerate(TITLES):
        cover = Image.new('P', (80, 104), 32)
        cover.putpalette(palette)
        draw = ImageDraw.Draw(cover)
        color = 34+i%4
        draw.rectangle((5, 5, 74, 98), outline=33)
        draw.rectangle((8, 8, 71, 22), fill=color)
        draw.polygon([(12, 82), (40, 28+i%6), (68, 82)], fill=color)
        draw.rectangle((28, 60, 51, 86), fill=32)
        draw_text(cover, fonts['body'], (10, 19), f'{i+1:02}', 32)
        draw_text(cover, fonts['micro'], (11, 95), 'TEST ONLY', 33)
        covers.append(cover.tobytes())
        releases = []
        for variant in range(2 if i == 0 else 1):
            path = f'fixture-media/{i+1:03}-{variant+1}.fixture'
            payload = (f'SPECTRUMDECK NON-PLAYABLE FIXTURE\nTitle: {title}\n'
                       f'Variant: {variant+1}\nNo ROM or Spectrum program is included.\n').encode()
            (OUT/path).write_bytes(payload)
            releases.append({'path': path, 'format': 'fixture', 'model': '48k',
                'label': f'UI test variant {variant+1}; launch unavailable',
                'sha256': hashlib.sha256(payload).hexdigest()})
        games.append({'id': str(uuid.uuid5(NAMESPACE, f'title-{i+1}')), 'title': title,
            'details': 'Original interface fixture. Not a downloadable or playable Spectrum game. '
                       'Used to test covers, selection, metadata and release identity.',
            'releases': releases, 'coverTile': i, 'collectionMask': 1 << (i%3)})
    manifest = {'schemaVersion': 1, 'generation': 1, 'games': games}
    (OUT/'catalog.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+'\n')
    art = encode_artwork(bytes(palette), covers)
    index = compile_catalog(manifest, OUT, allow_fixtures=True, artwork=art)
    catalog = decode_catalog(index)
    decode_artwork(art, catalog)
    (OUT/'index.bin').write_bytes(index)
    (OUT/'artwork.bin').write_bytes(art)

    canvas = Image.new('RGB', (320, 240), COLORS[0])
    draw = ImageDraw.Draw(canvas)
    draw_text(canvas, fonts['wordmark'], (12, 30), 'SpectrumDeck', COLORS[2])
    draw_text(canvas, fonts['hint'], (12, 47), 'All games / 20 test titles', COLORS[1])
    cover = Image.frombytes('P', (80, 104), covers[0])
    cover.putpalette(palette)
    canvas.paste(cover.convert('RGB'), (12, 64))
    for i in range(5):
        if i == 0:
            draw.rectangle((108, 61, 307, 87), fill=COLORS[1])
        color = COLORS[0] if i == 0 else COLORS[1]
        draw_text(canvas, fonts['title'], (115, 80+i*28), fit_text(fonts['title'], TITLES[i], 182), color)
    draw_text(canvas, fonts['hint'], (12, 185), 'Test only', COLORS[1])
    draw_text(canvas, fonts['hint'], (12, 201), 'No Play', COLORS[1])
    draw.line((12, 210, 307, 210), fill=COLORS[1])
    draw_text(canvas, fonts['hint'], (12, 229), 'A Play   X Details   Y Controls', COLORS[1])
    canvas.save(OUT/'library-native.png')
    review = ROOT/'design/typography/font-review'
    review.mkdir(parents=True, exist_ok=True)
    canvas.save(review/'accepted-native.png')
    canvas.resize((960, 720), Image.Resampling.NEAREST).save(review/'accepted-preview.png')
    canvas.resize((960, 720), Image.Resampling.NEAREST).save(OUT/'library-preview.png')
    sheet = Image.new('RGB', (5*96, 4*128), COLORS[0])
    for i, pixels in enumerate(covers):
        image = Image.frombytes('P', (80, 104), pixels)
        image.putpalette(palette)
        sheet.paste(image.convert('RGB'), ((i%5)*96+8, (i//5)*128+8))
    sheet.save(OUT/'cover-sheet.png')
    # Host fixture manifest only: no claim of APF slot integration or FAT atomicity.
    files = {name: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
             for name, data in [('index.bin', index), ('artwork.bin', art)]}
    (OUT/'publication.json').write_text(json.dumps({'schemaVersion': 1, 'generation': 1,
        'fixtureOnly': True, 'games': len(games), 'releases': len(catalog['releases']),
        'files': files}, indent=2)+'\n')
    print(json.dumps({'games': len(games), 'releases': len(catalog['releases']),
                      'indexBytes': len(index), 'artworkBytes': len(art)}))


if __name__ == '__main__':
    main()
