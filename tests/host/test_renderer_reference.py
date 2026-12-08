from pathlib import Path
import sys
import tempfile
import unittest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from renderer_reference import Renderer, UI_PALETTE_32, build_visual_review, decode_wordmark_sprite
from font_atlas import decode, draw_text
import text_fold


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.r = Renderer()
        self.palette = list(UI_PALETTE_32) + [(0, 0, 0)] * 224
        self.r.submit('palette', colors=self.palette)

    def commit(self):
        self.r.drain(64)
        self.r.present()
        self.r.vsync()

    def test_clip_and_front_ownership(self):
        self.r.submit('clip', x=1, y=2, w=2, h=2)
        self.r.submit('fill', x=-100, y=-100, w=32767, h=32767, color=1)
        before = bytes(self.r.front)
        self.r.drain(64)
        self.assertEqual(bytes(self.r.front), before)
        self.r.present()
        with self.assertRaises(ValueError):
            self.r.submit('fill', x=0, y=0, w=1, h=1, color=1)
        self.r.vsync()
        im = self.r.image()
        self.assertEqual(sum(p == UI_PALETTE_32[1] for p in im.get_flattened_data()), 4)
        self.assertEqual(im.getpixel((1, 2)), UI_PALETTE_32[1])

    def test_coverage_palette_and_64_queue(self):
        self.r.submit('fill', x=0, y=0, w=2, h=1, color=1)
        self.r.submit('clear', x=1, y=0, w=1, h=1)
        self.r.submit('fill', x=2, y=0, w=1, h=1, color=12)
        self.commit()
        im = self.r.image(Image.new('RGB', (320, 288), (160, 80, 32)))
        self.assertEqual(im.getpixel((0, 0)), UI_PALETTE_32[1])
        self.assertEqual(im.getpixel((1, 0)), (160, 80, 32))
        self.assertEqual(im.getpixel((2, 0)), (50, 25, 10))
        for _ in range(64):
            self.r.submit('clear', x=0, y=0, w=0, h=0)
        with self.assertRaises(ValueError):
            self.r.submit('clear', x=0, y=0, w=0, h=0)
        with self.assertRaises(ValueError):
            self.r.present()

    def test_blit_copy_and_expand_mono(self):
        pixels = bytearray([1] * 4)
        self.r.submit('blit', x=319, y=287, w=2, h=2, pixels=pixels)
        pixels[:] = bytes(4)
        spr = decode_wordmark_sprite((ROOT / 'assets/fonts/spectrumdeck-v1/wordmark-sprite.bin').read_bytes())
        self.r.submit('expand_mono', x=10, y=10, w=spr['width'], h=spr['height'],
                      stride=spr['stride'], bitmap=spr['bitmap'], color=3)
        self.commit()
        im = self.r.image()
        self.assertEqual(im.getpixel((319, 287)), UI_PALETTE_32[1])
        with self.assertRaises(ValueError):
            self.r.submit('blit', x=0, y=0, w=80, h=104, pixels=b'bad')

    def test_binary_font_parity_on_core_strikes(self):
        for font in ['tamzen-12-regular', 'tamzen-12-bold', 'tamzen-14-bold', 'tamzen-20-bold']:
            with self.subTest(font=font):
                r = Renderer()
                r.submit('palette', colors=self.palette)
                blob = (ROOT / f'assets/fonts/spectrumdeck-v1/{font}.bin').read_bytes()
                r.submit('text', x=-3, baseline=22, text='Café Spectrum £ → 🎮', font=blob, color=1)
                r.drain(64)
                r.present()
                r.vsync()
                expected = Image.new('RGB', (320, 288))
                draw_text(expected, decode(blob), (-3, 22), text_fold.fold_text('Café Spectrum £ → 🎮'), UI_PALETTE_32[1])
                self.assertEqual(r.image().tobytes(), expected.tobytes())

    def test_visual_review_generates_all_screens_and_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            manifest = build_visual_review(Path(td))
            self.assertEqual(manifest['queueLimit'], 64)
            self.assertEqual(
                set(manifest['screens']),
                {
                    'library',
                    'details',
                    'empty',
                    'recovery',
                    'm4_loading_curtain',
                    'm4_action_tray',
                    'm4_action_tray_input',
                    'm4_vkb',
                    'm4_controls',
                    'm4_binding',
                    'm4_core_settings',
                    'm4_confirm_stop',
                    'm6_load_error',
                    'm6_game_settings',
                    'm6_radial_overlay',
                    'boot_splash',
                },
            )
            self.assertEqual(manifest['screens']['library']['coverSize'], [72, 104])
            self.assertEqual(manifest['screens']['library']['coverReuseKey'],
                             manifest['screens']['details']['coverReuseKey'])
            self.assertGreaterEqual(len(manifest['inputsSHA256']), 8)


if __name__ == '__main__':
    unittest.main()
