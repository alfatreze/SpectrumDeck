"""Contract and malformed-input tests for host-generated companion assets."""
import copy
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
import catalog as c
import font_atlas as f

FIXTURE = ROOT/'fixtures/library-v1'


def recalc_index(data):
    data = bytearray(data)
    struct.pack_into('<I', data, 52, c.CRC(data[64:]))
    struct.pack_into('<I', data, 56, 0)
    struct.pack_into('<I', data, 56, c.CRC(data[:64]))
    return data


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((FIXTURE/'catalog.json').read_text())
        cls.index = (FIXTURE/'index.bin').read_bytes()
        cls.art = (FIXTURE/'artwork.bin').read_bytes()

    def compile(self, manifest):
        return c.compile_catalog(manifest, FIXTURE, True, self.art)

    def test_round_trip_and_determinism(self):
        self.assertEqual(self.compile(self.manifest), self.index)
        result = c.decode_catalog(self.index)
        self.assertEqual((len(result['games']), len(result['releases'])), (20, 21))
        self.assertEqual(result['games'][17]['title'], 'Café Espacial')
        self.assertEqual(result['games'][0]['releaseCount'], 2)
        self.assertEqual(c.decode_artwork(self.art, result)['tiles'], 20)
        self.assertTrue(all(r['formatId'] == 0 for r in result['releases']))

    def test_fixture_opt_in(self):
        with self.assertRaisesRegex(ValueError, 'allow-fixtures'):
            c.compile_catalog(self.manifest, FIXTURE, artwork=self.art)

    def test_crc_truncation_and_append(self):
        for data in (self.index[:63], self.index[:-1], self.index+b'x', self.index[:100]+b'x'+self.index[101:]):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                c.decode_catalog(data)

    def test_structural_corruption_with_valid_crc(self):
        # Header overlap, wrong stride, unknown flags, invalid default release,
        # orphan/overlapping ownership, mid-string pointer, unsupported feature.
        cases = [(36, '<I', 64), (48, '<H', 63), (60, '<I', 1),
                 (64+44, '<H', 2), (64+28, '<I', 1), (64+16, '<I', 1),
                 (64+20*64+44, '<I', 1)]
        for offset, fmt, value in cases:
            data = bytearray(self.index)
            struct.pack_into(fmt, data, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                c.decode_catalog(recalc_index(data))

    def test_future_minor_stride(self):
        fields = list(c.HEADER.unpack_from(self.index))
        ng, nr, go, ro, so = fields[6:11]
        games = b''.join(self.index[go+i*64:go+(i+1)*64]+bytes(4) for i in range(ng))
        releases = b''.join(self.index[ro+i*80:ro+(i+1)*80]+bytes(4) for i in range(nr))
        payload = games+releases+self.index[so:]
        fields[2], fields[4], fields[9], fields[10] = 1, 64+len(payload), 64+len(games), 64+len(games)+len(releases)
        fields[12], fields[13] = 68, 84
        data = recalc_index(c.HEADER.pack(*fields)+payload)
        self.assertEqual(c.decode_catalog(data)['version'], [1, 1])

    def test_unsafe_paths(self):
        for path in ('../evil', '/etc/passwd', 'x//y', 'x/./y', 'x\\y', 'C:evil', 'x\0y', 'x\ny'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                c.relative_path(path)

    def test_bad_authoring(self):
        changes = [('sha256', '0'*64), ('model', 'unknown'), ('path', 'missing.tap')]
        for field, value in changes:
            manifest = copy.deepcopy(self.manifest)
            manifest['games'][0]['releases'][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.compile(manifest)
        for field, value in [('defaultRelease', 2), ('title', 'é'*200), ('id', self.manifest['games'][1]['id'])]:
            manifest = copy.deepcopy(self.manifest)
            manifest['games'][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.compile(manifest)

    def test_missing_cover_and_missing_container(self):
        manifest = copy.deepcopy(self.manifest)
        manifest['games'][0].pop('coverTile')
        self.assertEqual(c.decode_catalog(self.compile(manifest))['games'][0]['artLength'], 0)
        manifest['games'][0]['coverTile'] = 20
        with self.assertRaisesRegex(ValueError, 'missing cover'):
            self.compile(manifest)
        with self.assertRaisesRegex(ValueError, 'artwork container'):
            c.compile_catalog(self.manifest, FIXTURE, True)

    def test_artwork_corruption(self):
        catalog = c.decode_catalog(self.index)
        for data in (self.art[:-1], self.art[:900]+b'x'+self.art[901:]):
            with self.assertRaises(ValueError):
                c.decode_artwork(data, catalog)
        # Preserve global CRCs while breaking an individual tile.
        data = bytearray(self.art)
        data[900] ^= 1
        struct.pack_into('<I', data, 32, c.CRC(data[40:]))
        struct.pack_into('<I', data, 36, 0)
        struct.pack_into('<I', data, 36, c.CRC(data[:40]))
        with self.assertRaisesRegex(ValueError, 'tile CRC'):
            c.decode_artwork(data, catalog)

    def test_ten_thousand_record_reference_decode(self):
        # Scale fixture constructed independently of compiler/media import.
        count = 10_000
        strings = b'Scale test\0fixture-media/scale.fixture\0'
        games, releases = [], []
        for i in range(count):
            games.append(c.GAME.pack(i.to_bytes(16, 'little'), 0, 0, 0, i, 1, 0, 0, 0, 0, 0, 0, 10, bytes(8)))
            releases.append(c.RELEASE.pack(i.to_bytes(32, 'little'), 11, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, bytes(8)))
        payload = b''.join(games+releases)+strings
        fields = [b'SDEKIDX1', 1, 0, 64, 64+len(payload), 1, count, count,
                  64, 64+count*64, 64+count*144, len(strings), 64, 80, 0, 0, 0]
        decoded = c.decode_catalog(recalc_index(c.HEADER.pack(*fields)+payload))
        self.assertEqual(len(decoded['games']), count)


class FontTests(unittest.TestCase):
    def test_sizes_metrics_and_fallback(self):
        supported = f.cmap_codepoints(f.FONT)
        for size in f.SIZES:
            data, metrics = f.bake(size, supported)
            self.assertEqual(data, (ROOT/f'assets/fonts/geist-square-v1/geist-square-{size}.bin').read_bytes())
            decoded = f.decode(data)
            self.assertEqual(decoded['size'], size)
            self.assertEqual(len(decoded['glyphs']), 196)
            self.assertIn(ord('é'), decoded['glyphs'])
            fallback = decoded['glyphs'][0xfffd]
            question = decoded['glyphs'][ord('?')]
            self.assertEqual(fallback[0].tobytes(), question[0].tobytes())
            for glyph in metrics['glyphs']:
                self.assertIsInstance(glyph['advance'], int)

    def test_bit_order(self):
        from PIL import Image
        image = Image.new('1', (9, 1))
        image.putpixel((0, 0), 1)
        image.putpixel((8, 0), 1)
        self.assertEqual(f.pack_bitmap(image), b'\x01\x01')
        self.assertEqual(f.unpack_bitmap(b'\x01\x01', 9, 1, 2).tobytes(), image.tobytes())

    def test_font_corruption_and_bounds(self):
        data = (ROOT/'assets/fonts/geist-square-v1/geist-square-12.bin').read_bytes()
        for bad in (data[:47], data[:-1], data[:500]+b'x'+data[501:]):
            with self.assertRaises(ValueError):
                f.decode(bad)
        bad = bytearray(data)
        struct.pack_into('<I', bad, 48+4, 0xffffffff)
        struct.pack_into('<I', bad, 36, c.CRC(bad[48:]))
        struct.pack_into('<I', bad, 40, 0)
        struct.pack_into('<I', bad, 40, c.CRC(bad[:48]))
        with self.assertRaisesRegex(ValueError, 'bitmap bounds'):
            f.decode(bad)


if __name__ == '__main__':
    unittest.main()
