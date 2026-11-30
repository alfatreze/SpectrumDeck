"""Verify native font cells, exact scaling and preservation of source bitmaps."""
import sys
import unittest
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
import review_pixel_fonts as r
from font_atlas import CODEPOINTS, decode


class PixelFontReviewTests(unittest.TestCase):
    def test_geist_ascii_grid(self):
        grid = r.geist_grid()
        self.assertEqual(grid['asciiOff38UnitGrid'],0)
        self.assertEqual(grid['dominantStepUnits'],38)
        self.assertAlmostEqual(grid['nativePpem'],26.31578947368421)
        self.assertGreater(grid['allOff38UnitGrid'],0)

    def test_tamzen_preserves_every_source_bitmap(self):
        for face in ('Tamzen5x9r','Tamzen6x12r','Tamzen7x14r','Tamzen7x14b','Tamzen10x20b'):
            source = r.read_bdf(r.TAMZEN/'bdf'/f'{face}.bdf')
            data,_ = r.pack_bdf(source)
            self.assertEqual(data,(r.OUT/f'{face}.bin').read_bytes())
            result=decode(data)
            for cp in CODEPOINTS:
                actual=result['glyphs'][cp]
                expected=source['glyphs'].get(cp,source['glyphs'][ord('?')])
                self.assertEqual(actual[0].size,expected[0].size)
                self.assertEqual(actual[0].tobytes(),expected[0].tobytes())
                self.assertEqual(actual[1:],expected[1:])

    def test_departure_exact_grid_and_double(self):
        source = r.exact_grid_outline(r.DEPARTURE,50,11)
        native=decode((r.OUT/'departure-11-grid.bin').read_bytes())
        large=decode((r.OUT/'departure-22-grid.bin').read_bytes())
        self.assertEqual(native['lineHeight'],14)
        # Independent expected shape: one-cell stems and a one-cell crossbar.
        h=native['glyphs'][ord('H')]
        self.assertEqual((h[0].size,h[1:]),((5,8),(7,1,-8)))
        self.assertEqual([''.join('1' if h[0].getpixel((x,y)) else '0' for x in range(5))
                          for y in range(8)],
                         ['10001','10001','10001','11111','10001','10001','10001','10001'])
        for cp in CODEPOINTS:
            a=native['glyphs'][cp]
            expected=source['glyphs'][cp]
            self.assertEqual(a[0].tobytes(),expected[0].tobytes())
            self.assertEqual(a[1:],expected[1:])
            b=large['glyphs'][cp]
            self.assertEqual(b[1:],tuple(x*2 for x in a[1:]))
            if a[0].width and a[0].height:
                doubled=a[0].resize((a[0].width*2,a[0].height*2),Image.Resampling.NEAREST)
                self.assertEqual(b[0].size,doubled.size)
                self.assertEqual(b[0].tobytes(),doubled.tobytes())

    def test_ambiguous_characters_are_distinct(self):
        for name in ('departure-11-grid','Tamzen6x12r','Tamzen7x14b'):
            atlas=decode((r.OUT/f'{name}.bin').read_bytes())
            for pair in ('0O','1I','Il'):
                a,b=[atlas['glyphs'][ord(cp)][0] for cp in pair]
                self.assertNotEqual((a.size,a.tobytes()),(b.size,b.tobytes()))

    def test_off_grid_outline_rejected(self):
        with self.assertRaisesRegex(ValueError,'Off-grid outline'):
            r.exact_grid_outline(r.FONT,38,26)


if __name__=='__main__': unittest.main()
