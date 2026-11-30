from pathlib import Path
import sys
import unittest
from PIL import Image
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools'))
from renderer_reference import Renderer
from font_atlas import decode,draw_text

class RendererTests(unittest.TestCase):
    def setUp(self):
        self.r=Renderer();self.palette=[(0,0,0)]*256;self.palette[1]=(255,255,255)
        self.r.submit('palette',colors=self.palette)
    def commit(self):self.r.drain(32);self.r.present();self.r.vsync()
    def test_clip_and_front_ownership(self):
        self.r.submit('clip',x=1,y=2,w=2,h=2);self.r.submit('fill',x=-100,y=-100,w=32767,h=32767,color=1)
        before=bytes(self.r.front);self.r.drain(32);self.assertEqual(bytes(self.r.front),before)
        self.r.present()
        with self.assertRaises(ValueError):self.r.submit('fill',x=0,y=0,w=1,h=1,color=1)
        self.r.vsync();im=self.r.image();self.assertEqual(sum(p==(255,255,255) for p in im.get_flattened_data()),4)
        self.assertEqual(im.getpixel((1,2)),(255,255,255))
    def test_coverage_palette_and_queue(self):
        self.r.submit('fill',x=0,y=0,w=2,h=1,color=1);self.r.submit('clear',x=1,y=0,w=1,h=1);self.commit()
        im=self.r.image(Image.new('RGB',(320,240),(1,2,3)))
        self.assertEqual(im.getpixel((0,0)),(255,255,255));self.assertEqual(im.getpixel((1,0)),(1,2,3))
        for _ in range(32):self.r.submit('clear',x=0,y=0,w=0,h=0)
        with self.assertRaises(ValueError):self.r.submit('clear',x=0,y=0,w=0,h=0)
        with self.assertRaises(ValueError):self.r.present()
    def test_blit_copy_and_edges(self):
        pixels=bytearray([1]*4);self.r.submit('blit',x=319,y=239,w=2,h=2,pixels=pixels);pixels[:]=bytes(4);self.commit()
        self.assertEqual(self.r.image().getpixel((319,239)),(255,255,255))
        with self.assertRaises(ValueError):self.r.submit('blit',x=0,y=0,w=80,h=104,pixels=b'bad')
    def test_binary_font_parity(self):
        for font in ['tamzen-9-regular','tamzen-12-regular','tamzen-14-bold','departure-22']:
            with self.subTest(font=font):
                r=Renderer();r.submit('palette',colors=self.palette)
                blob=(ROOT/f'assets/fonts/spectrumdeck-v1/{font}.bin').read_bytes()
                r.submit('text',x=-3,baseline=22,text='Café Spectrum £ → 🎮',font=blob,color=1);r.drain(32);r.present();r.vsync()
                expected=Image.new('RGB',(320,240));draw_text(expected,decode(blob),(-3,22),'Café Spectrum £ → 🎮',(255,255,255))
                self.assertEqual(r.image().tobytes(),expected.tobytes())

if __name__=='__main__':unittest.main()
