"""Accepted role mapping and editable-font pixel fidelity checks."""
import json
import sys
import unittest
from pathlib import Path
from PIL import Image
from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_ui_fonts import OUT, EDITABLE, FACES, SOURCES, add_ui_arrows
from pixel_font_sources import exact_grid_outline, read_bdf
from font_atlas import CODEPOINTS, decode, draw_text


class SelectedTypographyTests(unittest.TestCase):
    def test_accepted_role_mapping_and_integrity(self):
        import hashlib
        manifest=json.loads((OUT/'manifest.json').read_text())
        self.assertEqual(manifest['roles']['wordmark']['fontName']['family'],'Departure Mono')
        self.assertEqual(manifest['roles']['wordmark']['size'],22)
        for role in ('heading','title','body','body-bold','hint','micro','native','body-large'):
            self.assertTrue(manifest['roles'][role]['fontName']['family'].startswith('SpectrumDeck Tamzen'))
        for file in manifest['files'].values():
            data=(OUT/file['file']).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(),file['sha256'])
            self.assertEqual(len(data),file['bytes'])
            self.assertEqual(len(decode(data)['glyphs']),len(CODEPOINTS))

    def test_editable_tamzen_fonts_preserve_source_pixels(self):
        manifest=json.loads((OUT/'manifest.json').read_text())
        for name,face in FACES.items():
            font_file=ROOT/manifest['files'][name]['editableFile']
            source=read_bdf(SOURCES/'tamzen-1.11.6/bdf'/f'{face}.bdf')
            source=add_ui_arrows(source)
            source['glyphs'][0xfffd]=source['glyphs'][ord('?')]
            # Fresh outlines decoded independently and sampled on their 100-unit grid.
            outlined=exact_grid_outline(font_file,100,source['size'])
            for cp in CODEPOINTS:
                source['glyphs'].setdefault(cp,source['glyphs'][ord('?')])
                before=Image.new('1',(40,40));after=Image.new('1',(40,40))
                draw_text(before,source,(4,24),chr(cp),1)
                draw_text(after,outlined,(4,24),chr(cp),1)
                self.assertEqual(before.tobytes(),after.tobytes(),f'{name} U+{cp:04X}')
            font=TTFont(font_file)
            self.assertEqual(font['name'].getDebugName(1),manifest['files'][name]['fontName']['family'])
            self.assertEqual(font['name'].getDebugName(2),manifest['files'][name]['fontName']['style'])

    def test_original_ui_arrow_pattern(self):
        atlas=decode((OUT/'tamzen-12-regular.bin').read_bytes())
        right=atlas['glyphs'][0x2192][0]
        self.assertEqual([''.join('1' if right.getpixel((x,y)) else '0' for x in range(5)) for y in range(5)],
                         ['00100','00010','11111','00010','00100'])
        for cp,rotation in [(0x2191,90),(0x2190,180),(0x2193,270)]:
            self.assertEqual(atlas['glyphs'][cp][0].tobytes(),right.rotate(rotation).tobytes())


if __name__=='__main__':unittest.main()
