"""Contract and malformed-input tests for host-generated companion assets (v1.0 & v1.1)."""
import copy
import json
import struct
import sys
import unittest
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import build_ui_fonts as buf
import catalog as c
import font_atlas as f
import renderer_reference as rr
import text_fold as tf

FIXTURE = ROOT / 'fixtures/library-v1'


def recalc_index(data):
    data = bytearray(data)
    struct.pack_into('<I', data, 52, c.CRC(data[64:]))
    struct.pack_into('<I', data, 56, 0)
    struct.pack_into('<I', data, 56, c.CRC(data[:64]))
    return data


def recalc_art(data):
    data = bytearray(data)
    struct.pack_into('<I', data, 32, c.CRC(data[40:]))
    struct.pack_into('<I', data, 36, 0)
    struct.pack_into('<I', data, 36, c.CRC(data[:40]))
    return data


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((FIXTURE / 'catalog.json').read_text())
        cls.index = (FIXTURE / 'index.bin').read_bytes()
        cls.art = (FIXTURE / 'artwork.bin').read_bytes()

    def compile(self, manifest, minor=1):
        return c.compile_catalog(manifest, FIXTURE, True, self.art, minor=minor)

    def test_round_trip_and_determinism_v11(self):
        self.assertEqual(self.compile(self.manifest, minor=1), self.index)
        result = c.decode_catalog(self.index)
        self.assertEqual(result['version'], [1, 1])
        self.assertEqual((len(result['games']), len(result['releases'])), (20, 21))
        self.assertEqual(result['games'][17]['title'], 'Café Espacial')
        self.assertEqual(result['games'][0]['releaseCount'], 2)
        self.assertEqual(result['collections'], {0: 'Featured', 1: 'Arcade', 2: 'Adventure'})
        # Verify A-Z jump table hits matching initial entries
        self.assertEqual(result['azJump'][ord('o') - ord('a') + 1], 0)  # Orbit Station
        self.assertEqual(result['azJump'][ord('c') - ord('a') + 1], 3)  # Crystal Cavern
        self.assertEqual(result['azJump'][ord('z') - ord('a') + 1], c.INVALID_U32)

        art_info = c.decode_artwork(self.art, result)
        self.assertEqual(art_info['version'], [1, 1])
        self.assertEqual(art_info['paletteVersion'], 2)
        self.assertEqual(art_info['tiles'], 20)
        self.assertEqual(art_info['tileStride'], c.TILE_V11_BYTES)
        # Aspect ratios preserved inside 80x104
        sizes = {(m['width'], m['height']) for m in art_info['tileMeta']}
        self.assertIn((72, 104), sizes)
        self.assertIn((80, 96), sizes)
        self.assertTrue(all(r['formatId'] == 0 for r in result['releases']))

    def test_fixture_opt_in(self):
        with self.assertRaisesRegex(ValueError, 'allow-fixtures'):
            c.compile_catalog(self.manifest, FIXTURE, artwork=self.art)

    def test_crc_truncation_and_append(self):
        for data in (self.index[:63], self.index[:-1], self.index + b'x', self.index[:100] + b'x' + self.index[101:]):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                c.decode_catalog(data)

    def test_structural_and_nav_corruption_with_valid_crc(self):
        # Header overlap, wrong stride, unknown flags, invalid default release,
        # orphan/overlapping ownership, unsupported release feature.
        cases = [
            (36, '<I', 64),
            (48, '<H', 63),
            (60, '<I', 2),
            (64 + 44, '<H', 2),
            (64 + 28, '<I', 1),
            (64 + 16, '<I', 1),
            (64 + 20 * 64 + 44, '<I', 1),
        ]
        for offset, fmt, value in cases:
            data = bytearray(self.index)
            struct.pack_into(fmt, data, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                c.decode_catalog(recalc_index(data))

        # Corrupt NAV1 block while recalculating CRCs
        nav_off = len(self.index) - c.NAV_HEADER.size
        for rel_off, fmt, value in [
            (0, '<4s', b'BAD1'),        # bad magic
            (4, '<I', 20),              # azJump out of range
            (c.NAV_HEADER.size - 4, '<I', 1),  # non-zero reserved tail
        ]:
            data = bytearray(self.index)
            struct.pack_into(fmt, data, nav_off + rel_off, value)
            with self.subTest(nav_rel=rel_off), self.assertRaises(ValueError):
                c.decode_catalog(recalc_index(data))

    def test_future_minor_stride(self):
        # Verify future minor with flags=0 (no NAV1) and padded strides decodes cleanly.
        m_v10 = copy.deepcopy(self.manifest)
        m_v10.pop('collections', None)
        for g in m_v10['games']:
            g.pop('coverTile', None)
        base_idx = c.compile_catalog(m_v10, FIXTURE, True, None, minor=0)
        fields = list(c.HEADER.unpack_from(base_idx))
        ng, nr, go, ro, so = fields[6:11]
        games = b''.join(base_idx[go + i * 64 : go + (i + 1) * 64] + bytes(4) for i in range(ng))
        releases = b''.join(base_idx[ro + i * 80 : ro + (i + 1) * 80] + bytes(4) for i in range(nr))
        payload = games + releases + base_idx[so:]
        fields[2], fields[4], fields[9], fields[10] = 2, 64 + len(payload), 64 + len(games), 64 + len(games) + len(releases)
        fields[12], fields[13] = 68, 84
        data = recalc_index(c.HEADER.pack(*fields) + payload)
        self.assertEqual(c.decode_catalog(data)['version'], [1, 2])

    def test_ctl1_v12_round_trip_and_corruption(self):
        m_v12 = copy.deepcopy(self.manifest)
        kemp_binds = [
            {'kind': 'kempston', 'code': 3},
            {'kind': 'kempston', 'code': 2},
            {'kind': 'kempston', 'code': 1},
            {'kind': 'kempston', 'code': 0},
            {'kind': 'kempston', 'code': 4},
            {'kind': 'zx', 'code': 15, 'behavior': 'pulse'},
            {'kind': 'zx', 'code': 16, 'behavior': 'pulse'},
            {'kind': 'zx', 'code': 30, 'behavior': 'pulse'},
            {'kind': 'radial'},
            {'kind': 'zx', 'code': 35},
        ]
        qaop_binds = [
            {'kind': 'zx', 'code': 10}, {'kind': 'zx', 'code': 5},
            {'kind': 'zx', 'code': 26}, {'kind': 'zx', 'code': 25},
            {'kind': 'zx', 'code': 35}, {'kind': 'none'}, {'kind': 'none'}, {'kind': 'none'},
            {'kind': 'radial'}, {'kind': 'zx', 'code': 35},
        ]
        m_v12['games'][2]['controls'] = {
            'defaultScheme': 0,
            'schemes': [
                {'name': 'Kempston', 'bindings': kemp_binds},
                {'name': 'QAOP+Spc', 'bindings': qaop_binds},
            ],
            'layerBinds': [
                {'kind': 'zx', 'code': 30, 'behavior': 'pulse'},
                {'kind': 'zx', 'code': 35, 'behavior': 'pulse'},
                {'kind': 'zx', 'code': 15, 'behavior': 'pulse'},
                {'kind': 'zx', 'code': 16, 'behavior': 'pulse'},
            ],
            'macro': [
                {'code': 15, 'holdMs': 50, 'gapMs': 40},
                {'code': 30, 'holdMs': 60, 'gapMs': 0},
            ],
            'radial': [
                {'label': 'START', 'bind': {'kind': 'zx', 'code': 15, 'behavior': 'pulse'}},
                {'label': 'KEYS', 'bind': {'kind': 'zx', 'code': 16, 'behavior': 'pulse'}},
                {'label': 'PAUSE', 'bind': {'kind': 'zx', 'code': 0, 'behavior': 'pulse'}},
            ],
        }
        blob = c.compile_catalog(m_v12, FIXTURE, True, self.art, minor=2)
        dec = c.decode_catalog(blob)
        self.assertEqual(dec['version'], [1, 2])
        self.assertEqual(c.HEADER.unpack_from(blob)[-1], c.FLAG_V11_NAV | c.FLAG_V12_CTL)
        self.assertEqual(len(dec['controls']), 1)
        ent = dec['controls'][0]
        self.assertEqual(ent['gameIndex'], 2)
        self.assertEqual([s['name'] for s in ent['schemes']], ['Kempston', 'QAOP+Spc'])
        self.assertEqual(ent['macro'][0]['code'], 15)
        self.assertEqual(len(ent['radial']), 3)
        self.assertEqual(ent['radial'][0]['label'], 'START')

        # Mutate CTL1 magic and re-sign CRC -> must fail decode
        ctl_off = len(blob) - (c.CTL_HEADER.size + c.CTL_ENTRY_BYTES)
        bad = bytearray(blob)
        struct.pack_into('<4s', bad, ctl_off, b'BAD!')
        with self.assertRaisesRegex(ValueError, 'CTL1 header'):
            c.decode_catalog(recalc_index(bad))

        # Game without --minor 2 still cannot embed v1.2 controls
        with self.assertRaisesRegex(ValueError, 'minor=2'):
            c.compile_catalog(m_v12, FIXTURE, True, self.art, minor=1)

    def test_cp437_and_unsafe_paths(self):
        for path in ('../evil', '/etc/passwd', 'x//y', 'x/./y', 'x\\y', 'C:evil', 'x\0y', 'x\ny',
                     'games/日本語.tap', 'games/🎮.tap'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                c.relative_path(path)
        self.assertEqual(c.relative_path('games/Café_1984.tap'), 'games/Café_1984.tap')

    def test_bad_authoring(self):
        changes = [('sha256', '0' * 64), ('model', 'unknown'), ('path', 'missing.tap')]
        for field, value in changes:
            manifest = copy.deepcopy(self.manifest)
            manifest['games'][0]['releases'][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.compile(manifest)
        for field, value in [('defaultRelease', 2), ('title', 'é' * 200), ('id', self.manifest['games'][1]['id'])]:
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

    def test_artwork_v11_corruption_and_palette_isolation(self):
        catalog = c.decode_catalog(self.index)
        for data in (self.art[:-1], self.art[:900] + b'x' + self.art[901:]):
            with self.assertRaises(ValueError):
                c.decode_artwork(data, catalog)
        # Preserve global CRCs while breaking individual tile CRC
        data = bytearray(self.art)
        data[900] ^= 1
        with self.assertRaisesRegex(ValueError, 'tile CRC'):
            c.decode_artwork(recalc_art(data), catalog)
        # Reserved UI palette index (<32) inside a v1.1 cover pixel must fail
        im = Image.new('RGB', (160, 208), (120, 40, 200))
        tw, th, pal672, pix = c.quantize_cover_image(im)
        bad_pix = bytearray(pix)
        bad_pix[0] = 5  # illegal UI index!
        with self.assertRaisesRegex(ValueError, 'reserved UI index'):
            c.encode_artwork_v11(bytes(768), [(tw, th, pal672, bytes(bad_pix))])

    def test_ten_thousand_record_reference_decode(self):
        count = 10_000
        strings = b'Scale test\0fixture-media/scale.fixture\0'
        games, releases = [], []
        for i in range(count):
            games.append(c.GAME.pack(i.to_bytes(16, 'little'), 0, 0, 0, i, 1, 0, 0, 0, 0, 0, 0, 10, bytes(8)))
            releases.append(c.RELEASE.pack(i.to_bytes(32, 'little'), 11, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, bytes(8)))
        payload = b''.join(games + releases) + strings
        fields = [b'SDEKIDX1', 1, 0, 64, 64 + len(payload), 1, count, count,
                  64, 64 + count * 64, 64 + count * 144, len(strings), 64, 80, 0, 0, 0]
        decoded = c.decode_catalog(recalc_index(c.HEADER.pack(*fields) + payload))
        self.assertEqual(len(decoded['games']), count)


class SpectrumDeckFontAndTextTests(unittest.TestCase):
    def test_core_m2_font_budget_and_wordmark_sprite(self):
        font_root = ROOT / 'assets/fonts/spectrumdeck-v1'
        manifest = json.loads((font_root / 'manifest.json').read_text())
        self.assertEqual(len(manifest['coreM2Strikes']), 4)
        total = 0
        for strike in manifest['coreM2Strikes']:
            blob = (font_root / strike).read_bytes()
            total += len(blob)
            decoded = f.decode(blob)
            self.assertEqual(len(decoded['glyphs']), 196)
        self.assertLessEqual(total, 35_000)

        sprite_blob = (font_root / 'wordmark-sprite.bin').read_bytes()
        self.assertLessEqual(len(sprite_blob), 600)
        spr = rr.decode_wordmark_sprite(sprite_blob)
        self.assertGreater(spr['width'], 80)
        self.assertGreater(spr['height'], 10)

    def test_text_folding_and_fixed_ui_string_fit(self):
        self.assertEqual(tf.fold_text('“Café” — Stage 1… 🎮'), '"Café" - Stage 1... ?')
        font_root = ROOT / 'assets/fonts/spectrumdeck-v1'
        loaded = {}
        for font_name, label, max_w in rr.UI_FIXED_STRINGS:
            if font_name not in loaded:
                loaded[font_name] = f.decode((font_root / font_name).read_bytes())
            px_w = rr.measure_text(loaded[font_name], label)
            with self.subTest(label=label, font=font_name):
                self.assertLessEqual(px_w, max_w, f'{label!r} ({px_w}px) exceeds {max_w}px')

    def test_bit_order_and_font_corruption(self):
        image = Image.new('1', (9, 1))
        image.putpixel((0, 0), 1)
        image.putpixel((8, 0), 1)
        self.assertEqual(f.pack_bitmap(image), b'\x01\x01')
        self.assertEqual(f.unpack_bitmap(b'\x01\x01', 9, 1, 2).tobytes(), image.tobytes())

        data = (ROOT / 'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin').read_bytes()
        for bad in (data[:47], data[:-1], data[:500] + b'x' + data[501:]):
            with self.assertRaises(ValueError):
                f.decode(bad)
        bad = bytearray(data)
        struct.pack_into('<I', bad, 48 + 4, 0xffffffff)
        struct.pack_into('<I', bad, 36, c.CRC(bad[48:]))
        struct.pack_into('<I', bad, 40, 0)
        struct.pack_into('<I', bad, 40, c.CRC(bad[:48]))
        with self.assertRaisesRegex(ValueError, 'bitmap bounds'):
            f.decode(bad)


if __name__ == '__main__':
    unittest.main()
