"""Indexed/coverage renderer oracle and M2 visual-review generator.

No FPGA, SRAM or scanout timing claim; mirrors the M2 64-entry command ring,
0..31 UI palette reservation, per-cover 32..255 palettes (ADR-006), wordmark sprite +
4 core Tamzen strikes (ADR-007), and Helios-style screen composition.
"""
from collections import deque
import hashlib
import json
import struct
from pathlib import Path
from PIL import Image
import catalog
import font_atlas
import text_fold

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 320, 288
OVERLAY_HEIGHT = 240
SPRITE_HEADER = struct.Struct('<8s4H')
SCRIM_INDEX = 12

# Reserved UI palette slots 0..31 (UI_SPEC.md section 5); indices 32..255 belong to active cover.
UI_PALETTE_12 = [
    (0x10, 0x10, 0x10),  # 0: Ink black background
    (0xF5, 0xF3, 0xE8),  # 1: Cream paper
    (0xB7, 0xB7, 0xAA),  # 2: Muted label on ink
    (0xFF, 0x51, 0x4B),  # 3: SpectrumDeck red accent / rail
    (0xEF, 0xD3, 0x47),  # 4: Yellow chapter accent
    (0x57, 0xB8, 0x79),  # 5: Green chapter accent
    (0x48, 0xBB, 0xCE),  # 6: Cyan connector accent
    (0x5D, 0x8F, 0xDB),  # 7: Blue chapter rail
    (0x1C, 0x1C, 0x1E),  # 8: Elevated dark card fill
    (0x3A, 0x3A, 0x3C),  # 9: Dark hairline divider
    (0xD2, 0xCE, 0xC2),  # 10: Light divider / card on paper
    (0x5C, 0x5C, 0x56),  # 11: Secondary dark text on paper
]
UI_PALETTE_32 = UI_PALETTE_12 + [(0, 0, 0)] * (32 - len(UI_PALETTE_12))

# Build-time fixed-string pixel-fit contract (font_file, label, max_width_px).
UI_FIXED_STRINGS = [
    ('tamzen-12-regular.bin', 'ALL GAMES', 140),
    ('tamzen-12-regular.bin', 'A Play  X Info  Y Settings  SEL A-Z', 296),
    ('tamzen-12-regular.bin', 'Left/Right Letter   A Jump   B Cancel', 296),
    ('tamzen-12-bold.bin', 'GAME DETAILS', 160),
    ('tamzen-14-bold.bin', '48K', 110),
    ('tamzen-12-regular.bin', 'A Play  X Settings  Y Controls  B Back', 292),
    ('tamzen-12-regular.bin', 'Left/Right Side  X Settings  Y Controls', 292),
    ('tamzen-20-bold.bin', 'No library found', 296),
    ('tamzen-12-regular.bin', 'Copy index & artwork onto SD card', 296),
    ('tamzen-12-regular.bin', 'Start  Boot ZX Spectrum 128K', 220),
    ('tamzen-20-bold.bin', 'Missing Spectrum ROM', 288),
    ('tamzen-12-regular.bin', 'Place valid 48K/128K boot.rom in', 288),
    ('tamzen-12-regular.bin', 'A Retry   B Back to Library', 288),
    ('tamzen-12-bold.bin', 'LAUNCHING', 198),
    ('tamzen-12-bold.bin', 'LOAD FAILED', 198),
    ('tamzen-12-regular.bin', 'Hold Start + Select for Action Tray in game', 296),
    ('tamzen-12-bold.bin', 'GAME', 38),
    ('tamzen-12-bold.bin', 'INPUT', 42),
    ('tamzen-12-regular.bin', 'L/R', 24),
    ('tamzen-12-bold.bin', 'GAME RUNNING', 100),
    ('tamzen-12-bold.bin', '> Quick Save', 296),
    ('tamzen-12-regular.bin', '  Quick Load', 296),
    ('tamzen-12-regular.bin', '  Swap Tape', 92),
    ('tamzen-12-regular.bin', '  Screen FX', 92),
    ('tamzen-12-regular.bin', '  Audio FX', 92),
    ('tamzen-12-regular.bin', '  Core Settings', 296),
    ('tamzen-12-regular.bin', '  Return to Library', 296),
    ('tamzen-12-bold.bin', '> Virtual Keyboard', 296),
    ('tamzen-12-regular.bin', 'Virtual Keyboard', 210),
    ('tamzen-12-regular.bin', '  Quick Wheel', 296),
    ('tamzen-12-regular.bin', '  Start Macro', 296),
    ('tamzen-12-regular.bin', '  Controls & Binding', 296),
    ('tamzen-12-regular.bin', 'Controls & Binding', 210),
    ('tamzen-12-regular.bin', 'Core Settings', 210),
    ('tamzen-12-regular.bin', 'Return to Library', 210),
    ('tamzen-12-regular.bin', 'A Select   B Resume', 212),
    ('tamzen-12-regular.bin', 'A Select   L/R Tab   B Resume', 236),
    ('tamzen-12-regular.bin', 'A Swap  X Play/Pause  L/R Tab', 236),
    ('tamzen-12-regular.bin', 'Left/Right Change  L/R Tab  B Back', 236),
    ('tamzen-12-bold.bin', 'ZX KEYBOARD', 96),
    ('tamzen-12-regular.bin', 'A Key   X Caps   Y Sym   B Tray', 236),
    ('tamzen-12-regular.bin', 'A Key   X Caps   Y Sym   B Game', 236),
    ('tamzen-14-bold.bin', 'CONTROLS', 150),
    ('tamzen-12-bold.bin', 'Menu Shortcut', 84),
    ('tamzen-12-bold.bin', 'Keyboard', 84),
    ('tamzen-12-bold.bin', 'Quick Wheel', 84),
    ('tamzen-12-bold.bin', '< Start (hold) >', 182),
    ('tamzen-12-bold.bin', '< Start + Select >', 182),
    ('tamzen-12-bold.bin', '< Select (hold) >', 182),
    ('tamzen-12-bold.bin', '< L + Select >', 182),
    ('tamzen-12-bold.bin', '< R + Select >', 182),
    ('tamzen-12-bold.bin', '< Per-Button >', 182),
    ('tamzen-12-regular.bin', 'A Edit  X Reset  Y Save  B Back', 292),
    ('tamzen-12-bold.bin', 'Reset to Default', 142),
    ('tamzen-14-bold.bin', 'BIND POCKET: A', 290),
    ('tamzen-12-bold.bin', '< Virtual Keyboard >', 170),
    ('tamzen-12-bold.bin', '< Quick Wheel >', 170),
    ('tamzen-12-bold.bin', '< Start Macro >', 170),
    ('tamzen-12-bold.bin', '< Menu Layer >', 170),
    ('tamzen-12-regular.bin', 'A Apply   Left/Right Change   B Cancel', 292),
    ('tamzen-14-bold.bin', 'CORE SETTINGS', 160),
    ('tamzen-12-regular.bin', 'Screen FX', 124),
    ('tamzen-12-bold.bin', '< High Contrast >', 152),
    ('tamzen-14-bold.bin', 'GAME SETTINGS', 144),
    ('tamzen-12-regular.bin', 'Left/Right Edit  A Trigger  B Back', 292),
    ('tamzen-12-regular.bin', 'Left/Right Edit  X Reset  B Back', 292),
    ('tamzen-12-bold.bin', 'END SESSION', 160),
    ('tamzen-20-bold.bin', 'Return to Library?', 288),
    ('tamzen-12-bold.bin', 'A  Stop Game & Open Library', 236),
    ('tamzen-12-regular.bin', 'B  Keep Playing', 288),
    ('tamzen-12-bold.bin', 'QUICK WHEEL', 92),
    ('tamzen-12-regular.bin', 'A Send   D-Pad Aim   B/L Close', 260),
]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def measure_text(atlas, value):
    folded = text_fold.fold_text(value)
    return sum(atlas['glyphs'].get(ord(ch), atlas['glyphs'][0xfffd])[1] for ch in folded)


def fit_text(atlas, value, max_width):
    folded = text_fold.fold_text(value)
    if measure_text(atlas, folded) <= max_width:
        return folded
    ellipsis = '...'
    trimmed = folded
    while trimmed and measure_text(atlas, trimmed + ellipsis) > max_width:
        trimmed = trimmed[:-1]
    return (trimmed.rstrip() + ellipsis) if trimmed else '?'


def wrap_text(atlas, value, max_width, max_lines=3):
    words = text_fold.fold_text(value).split()
    lines, cur = [], ''
    for word in words:
        cand = f'{cur} {word}'.strip()
        if measure_text(atlas, cand) <= max_width or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = word
            if len(lines) == max_lines - 1:
                break
    if len(lines) < max_lines and cur:
        rest_start = len(' '.join(lines).split())
        rem_words = words[rest_start:]
        lines.append(fit_text(atlas, ' '.join(rem_words), max_width))
    return lines


def decode_wordmark_sprite(blob):
    check(len(blob) >= SPRITE_HEADER.size, 'short wordmark sprite')
    magic, w, h, stride, reserved = SPRITE_HEADER.unpack_from(blob)
    check(magic == b'SDEKSPR1' and reserved == 0 and stride == (w + 7) // 8, 'invalid wordmark sprite')
    bitmap = blob[SPRITE_HEADER.size:]
    check(len(bitmap) == stride * h, 'wordmark bitmap length mismatch')
    return {'width': w, 'height': h, 'stride': stride, 'bitmap': bitmap}


class Renderer:
    def __init__(self, width=WIDTH, height=HEIGHT):
        self.width = width
        self.height = height
        self.front = bytearray(width * height)
        self.back = bytearray(width * height)
        self.front_coverage = bytearray(width * height // 8)
        self.back_coverage = bytearray(width * height // 8)
        self.palette = [(0, 0, 0)] * 256
        self.back_palette = list(self.palette)
        self.clip = (0, 0, width, height)
        self.queue = deque()
        self.pending = False
        self.frames = 0

    def submit(self, operation, **args):
        check(not self.pending, 'frame pending')
        check(len(self.queue) < 64, 'queue full')
        check(operation in ('clip', 'fill', 'clear', 'blit', 'expand_mono', 'text', 'palette'), 'command')
        if operation in ('clip', 'fill', 'clear', 'blit'):
            expected = (
                {'x', 'y', 'w', 'h', 'pixels'}
                if operation == 'blit'
                else {'x', 'y', 'w', 'h', 'color'}
                if operation == 'fill'
                else {'x', 'y', 'w', 'h'}
            )
            check(set(args) == expected, 'rectangle fields')
            for key in ('x', 'y', 'w', 'h'):
                check(type(args[key]) is int and -32768 <= args[key] <= 32767, 'coordinate')
            check(args['w'] >= 0 and args['h'] >= 0, 'negative extent')
        if operation == 'fill':
            check(type(args['color']) is int and 0 <= args['color'] < 256, 'color')
        if operation == 'blit':
            check(args['w'] * args['h'] <= 8320 and len(args['pixels']) == args['w'] * args['h'], 'blit length')
            args['pixels'] = bytes(args['pixels'])
        if operation == 'expand_mono':
            check(set(args) == {'x', 'y', 'w', 'h', 'stride', 'bitmap', 'color'}, 'expand_mono fields')
            for key in ('x', 'y', 'w', 'h', 'stride'):
                check(type(args[key]) is int and -32768 <= args[key] <= 32767, 'expand_mono coordinate')
            check(args['w'] >= 0 and args['h'] >= 0 and args['stride'] >= (args['w'] + 7) // 8, 'expand_mono bounds')
            check(type(args['color']) is int and 0 <= args['color'] < 256, 'color')
            args['bitmap'] = bytes(args['bitmap'])
            check(len(args['bitmap']) >= args['stride'] * args['h'], 'expand_mono bitmap short')
        if operation == 'text':
            check(set(args) == {'x', 'baseline', 'text', 'font', 'color'}, 'text fields')
            check(
                type(args['x']) is int
                and type(args['baseline']) is int
                and -32768 <= args['x'] <= 32767
                and -32768 <= args['baseline'] <= 32767,
                'text coordinate',
            )
            check(isinstance(args['text'], str) and len(args['text'].encode()) <= 255 and '\0' not in args['text'], 'text bound')
            check(type(args['color']) is int and 0 <= args['color'] < 256, 'color')
            args['font'] = font_atlas.decode(bytes(args['font']))
        if operation == 'palette':
            check(set(args) == {'colors'} and len(args['colors']) == 256, 'palette length')
            args['colors'] = [tuple(color) for color in args['colors']]
            check(all(len(color) == 3 and all(type(c) is int and 0 <= c < 256 for c in color) for color in args['colors']), 'palette RGB')
        self.queue.append((operation, args))

    def _pixel(self, x, y, color, covered=True):
        cx, cy, cw, ch = self.clip
        if not (0 <= x < self.width and 0 <= y < self.height and cx <= x < cx + cw and cy <= y < cy + ch):
            return
        offset = y * self.width + x
        mask = 1 << (offset & 7)
        if covered:
            self.back[offset] = color
            self.back_coverage[offset // 8] |= mask
        else:
            self.back_coverage[offset // 8] &= 255 ^ mask

    def drain(self, budget=1):
        check(type(budget) is int and budget >= 0, 'command budget')
        for _ in range(min(budget, len(self.queue))):
            operation, args = self.queue.popleft()
            if operation == 'palette':
                self.back_palette = args['colors']
                continue
            if operation == 'clip':
                x, y, w, h = (args[k] for k in ('x', 'y', 'w', 'h'))
                left = max(0, x)
                top = max(0, y)
                self.clip = (left, top, max(0, min(self.width, x + w) - left), max(0, min(self.height, y + h) - top))
                continue
            if operation == 'expand_mono':
                x, y, w, h, stride, bitmap, color = (args[k] for k in ('x', 'y', 'w', 'h', 'stride', 'bitmap', 'color'))
                for gy in range(h):
                    for gx in range(w):
                        if bitmap[gy * stride + (gx >> 3)] & (1 << (gx & 7)):
                            self._pixel(x + gx, y + gy, color)
                continue
            if operation == 'text':
                x = args['x']
                font = args['font']
                for ch in text_fold.fold_text(args['text']):
                    bitmap, advance, bx, by = font['glyphs'].get(ord(ch), font['glyphs'][0xfffd])
                    for gy in range(bitmap.height):
                        for gx in range(bitmap.width):
                            if bitmap.getpixel((gx, gy)):
                                self._pixel(x + bx + gx, args['baseline'] + by + gy, args['color'])
                    x += advance
                continue
            x, y, w, h = (args[k] for k in ('x', 'y', 'w', 'h'))
            cx, cy, cw, ch = self.clip
            for py in range(max(0, y, cy), min(self.height, y + h, cy + ch)):
                for px in range(max(0, x, cx), min(self.width, x + w, cx + cw)):
                    color = args['pixels'][(py - y) * w + px - x] if operation == 'blit' else args.get('color', 0)
                    self._pixel(px, py, color, operation != 'clear')
        return len(self.queue)

    def present(self):
        check(not self.queue and not self.pending, 'presentation requires drained queue')
        self.pending = True

    def vsync(self):
        if not self.pending:
            return False
        self.front, self.back = self.back, self.front
        self.front_coverage, self.back_coverage = self.back_coverage, self.front_coverage
        self.palette, self.back_palette = self.back_palette, self.palette
        self.pending = False
        self.frames += 1
        self.clip = (0, 0, self.width, self.height)
        return True

    def image(self, guest=None):
        if guest is None:
            guest = Image.new('RGB', (self.width, self.height), (0, 0, 0))
        check(guest.size == (self.width, self.height), 'guest dimensions')
        result = guest.convert('RGB').copy()
        for offset, index in enumerate(self.front):
            if self.front_coverage[offset // 8] & (1 << (offset & 7)):
                px = offset % self.width
                py = offset // self.width
                if index == SCRIM_INDEX:
                    gr, gg, gb = result.getpixel((px, py))
                    result.putpixel((px, py), ((gr >> 2) + (gr >> 4), (gg >> 2) + (gg >> 4), (gb >> 2) + (gb >> 4)))
                else:
                    result.putpixel((px, py), self.palette[index])
        return result


def _palette_with_cover(art_bytes, tile_meta_entry):
    off = tile_meta_entry['offset'] + catalog.TILE.size
    pal672 = art_bytes[off : off + 672]
    colors = list(UI_PALETTE_32)
    for idx in range(224):
        colors.append((pal672[idx * 3], pal672[idx * 3 + 1], pal672[idx * 3 + 2]))
    tw, th = tile_meta_entry['width'], tile_meta_entry['height']
    pix = art_bytes[off + 672 : off + 672 + tw * th]
    return colors, tw, th, pix


def _rel(path):
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return path.name


def _commit(r, out_dir, name, background=None):
    r.drain(64)
    r.present()
    r.vsync()
    native = out_dir / f'{name}-native.png'
    preview = out_dir / f'{name}-preview.png'
    im = r.image(background)
    im.save(native)
    im.resize((r.width * 3, r.height * 3), Image.Resampling.NEAREST).save(preview)
    return {
        'native': _rel(native),
        'preview': _rel(preview),
        'frontSHA256': hashlib.sha256(r.front + r.front_coverage).hexdigest(),
    }


def _mock_spectrum_bg():
    """Simulated bordered 256x192 ZX Spectrum frame inside 320x240 for overlay previews."""
    bg = Image.new('RGB', (WIDTH, OVERLAY_HEIGHT), (24, 96, 132))
    for y in range(24, 216):
        for x in range(32, 288):
            band = (x + y) // 24
            col = (210, 210, 210) if y < 64 else ((18, 28, 48) if (band & 1) == 0 else (34, 52, 86))
            bg.putpixel((x, y), col)
    return bg


def build_visual_review(out_dir=ROOT / 'build/previews'):
    """Render all 4 distinct M2 UI states with core Tamzen strikes & per-cover v1.1 artwork."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fixture = ROOT / 'fixtures/library-v1'
    index_blob = (fixture / 'index.bin').read_bytes()
    art_blob = (fixture / 'artwork.bin').read_bytes()
    cat = catalog.decode_catalog(index_blob)
    art_meta = catalog.decode_artwork(art_blob, cat)

    fontroot = ROOT / 'assets/fonts/spectrumdeck-v1'
    sprite_blob = (fontroot / 'wordmark-sprite.bin').read_bytes()
    sprite = decode_wordmark_sprite(sprite_blob)
    f12r = (fontroot / 'tamzen-12-regular.bin').read_bytes()
    f12b = (fontroot / 'tamzen-12-bold.bin').read_bytes()
    f14b = (fontroot / 'tamzen-14-bold.bin').read_bytes()
    f20b = (fontroot / 'tamzen-20-bold.bin').read_bytes()
    a12r = font_atlas.decode(f12r)
    a14b = font_atlas.decode(f14b)

    # Pick tile 1 (72x104 non-square aspect!) so aspect-ratio centering is visibly demonstrated
    sel_idx = 1
    sel_game = cat['games'][sel_idx]
    cover_colors, tw, th, cover_pix = _palette_with_cover(art_blob, art_meta['tileMeta'][sel_idx])

    screens = {}

    # 1. LIBRARY screen (320x288 black ink canvas, wordmark sprite + 4 stripes, cover + tag left, 5 rows right)
    r = Renderer()
    r.submit('palette', colors=cover_colors)
    r.submit('fill', x=0, y=0, w=320, h=288, color=0)
    r.submit('expand_mono', x=12, y=10, w=sprite['width'], h=sprite['height'],
             stride=sprite['stride'], bitmap=sprite['bitmap'], color=3)
    for i in range(4):
        r.submit('fill', x=12 + i * 16, y=34, w=16, h=3, color=3 + i)
    r.submit('text', x=12, baseline=56, text='ALL GAMES', font=f12r, color=2)
    r.submit('text', x=256, baseline=56, text=f'{sel_idx + 1:02d} / {len(cat["games"]):02d}', font=f12r, color=2)
    r.submit('fill', x=12, y=68, w=80, h=104, color=8)
    r.submit('blit', x=12 + (80 - tw) // 2, y=68 + (104 - th) // 2, w=tw, h=th, pixels=cover_pix)
    r.submit('fill', x=12, y=180, w=80, h=1, color=9)
    r.submit('text', x=12, baseline=198, text='48K / TZX', font=f12r, color=2)
    for row in range(5):
        gi = row
        g = cat['games'][gi]
        ry = 68 + row * 30
        selected = (gi == sel_idx)
        if selected:
            r.submit('fill', x=104, y=ry, w=204, h=26, color=1)
        label = fit_text(a14b, ('> ' if selected else '  ') + g['title'], 192)
        r.submit('text', x=110, baseline=ry + 18, text=label, font=f14b if selected else f12b, color=0 if selected else 1)
    meta_line = fit_text(a12r, cat['releases'][sel_game['firstRelease']]['path'], 296)
    r.submit('text', x=12, baseline=240, text=meta_line, font=f12r, color=2)
    r.submit('fill', x=12, y=260, w=296, h=1, color=9)
    r.submit('text', x=12, baseline=276, text='A Play  X Info  Y Settings  SEL A-Z', font=f12r, color=1)
    screens['library'] = _commit(r, out_dir, 'library')
    screens['library'].update({'coverReuseKey': sel_game['id'], 'coverSize': [tw, th]})

    # 2. DETAILS screen (320x288 paper canvas, blue rail, cover left & wrapped metadata)
    r = Renderer()
    r.submit('palette', colors=cover_colors)
    r.submit('fill', x=0, y=0, w=320, h=288, color=1)
    r.submit('fill', x=0, y=0, w=4, h=288, color=7)
    r.submit('text', x=14, baseline=22, text='GAME DETAILS', font=f12b, color=7)
    r.submit('text', x=14, baseline=48, text=fit_text(font_atlas.decode(f20b), sel_game['title'], 294), font=f20b, color=0)
    r.submit('fill', x=14, y=62, w=80, h=104, color=10)
    r.submit('blit', x=14 + (80 - tw) // 2, y=62 + (104 - th) // 2, w=tw, h=th, pixels=cover_pix)
    r.submit('text', x=106, baseline=78, text='48K', font=f14b, color=0)
    desc = sel_game.get('details') or cat['releases'][sel_game['firstRelease']]['path']
    for li, line in enumerate(wrap_text(a12r, desc, 198, max_lines=6)):
        r.submit('text', x=106, baseline=102 + li * 15, text=line, font=f12r, color=11)
    if sel_game.get('details'):
        r.submit('text', x=14, baseline=214, text=fit_text(a12r, cat['releases'][sel_game['firstRelease']]['path'], 292), font=f12r, color=11)
    r.submit('text', x=14, baseline=236, text='X customizes game, Y maps controls.', font=f12r, color=11)
    r.submit('fill', x=14, y=260, w=292, h=1, color=10)
    r.submit('text', x=14, baseline=276, text='A Play  X Settings  Y Controls  B Back', font=f12r, color=0)
    screens['details'] = _commit(r, out_dir, 'details')
    screens['details'].update({'coverReuseKey': sel_game['id'], 'coverSize': [tw, th]})

    # 3. EMPTY LIBRARY screen (320x288)
    r = Renderer()
    r.submit('palette', colors=UI_PALETTE_32 + [(0, 0, 0)] * 224)
    r.submit('fill', x=0, y=0, w=320, h=288, color=0)
    r.submit('expand_mono', x=12, y=10, w=sprite['width'], h=sprite['height'],
             stride=sprite['stride'], bitmap=sprite['bitmap'], color=3)
    for i in range(4):
        r.submit('fill', x=12 + i * 16, y=34, w=16, h=3, color=3 + i)
    r.submit('text', x=12, baseline=104, text='No library found', font=f20b, color=1)
    r.submit('text', x=12, baseline=134, text='Copy index & artwork onto SD card', font=f12r, color=2)
    r.submit('text', x=12, baseline=152, text='or press Start to boot ZX Spectrum 128K.', font=f12r, color=2)
    r.submit('fill', x=12, y=180, w=236, h=26, color=1)
    r.submit('text', x=20, baseline=197, text='Start  Boot ZX Spectrum 128K', font=f12b, color=0)
    r.submit('fill', x=12, y=260, w=296, h=1, color=9)
    r.submit('text', x=12, baseline=276, text='Y Settings   B Rescan SD   Guest: Held', font=f12r, color=2)
    screens['empty'] = _commit(r, out_dir, 'empty')

    # 4. RECOVERY screen (320x288)
    r = Renderer()
    r.submit('palette', colors=UI_PALETTE_32 + [(0, 0, 0)] * 224)
    r.submit('fill', x=0, y=0, w=320, h=288, color=1)
    r.submit('fill', x=0, y=0, w=4, h=288, color=3)
    r.submit('text', x=16, baseline=26, text='RECOVERY', font=f12b, color=3)
    r.submit('text', x=16, baseline=74, text='Missing Spectrum ROM', font=f20b, color=0)
    r.submit('text', x=16, baseline=108, text='Place valid 48K/128K boot.rom in', font=f12r, color=11)
    r.submit('text', x=16, baseline=126, text='Assets/spectrumdeck/alfatreze.SpectrumDeck', font=f12r, color=11)
    r.submit('fill', x=16, y=164, w=232, h=26, color=0)
    r.submit('text', x=24, baseline=181, text='A Retry   B Back to Library', font=f12b, color=1)
    r.submit('fill', x=16, y=260, w=288, h=1, color=10)
    r.submit('text', x=16, baseline=276, text='B Back   Guest: Held', font=f12r, color=11)
    screens['recovery'] = _commit(r, out_dir, 'recovery')

    a12b = font_atlas.decode(f12b)
    spectrum_bg = _mock_spectrum_bg()
    ui_only_pal = UI_PALETTE_32 + [(0, 0, 0)] * 224

    # 5. M4 SEAMLESS LOADING CURTAIN (320x288)
    r = Renderer()
    r.submit('palette', colors=cover_colors)
    r.submit('fill', x=0, y=0, w=320, h=288, color=0)
    r.submit('expand_mono', x=12, y=10, w=sprite['width'], h=sprite['height'],
             stride=sprite['stride'], bitmap=sprite['bitmap'], color=3)
    for i in range(4):
        r.submit('fill', x=12 + i * 16, y=34, w=16, h=3, color=3 + i)
    r.submit('fill', x=12, y=76, w=80, h=104, color=8)
    r.submit('blit', x=12 + (80 - tw) // 2, y=76 + (104 - th) // 2, w=tw, h=th, pixels=cover_pix)
    r.submit('text', x=108, baseline=92, text='LAUNCHING', font=f12b, color=6)
    r.submit('text', x=108, baseline=120, text=fit_text(a14b, sel_game['title'], 198), font=f14b, color=1)
    r.submit('text', x=108, baseline=148, text='Auto-loading tape...', font=f12r, color=4)
    for i in range(4):
        r.submit('fill', x=108 + i * 36, y=166, w=32, h=4, color=3 + i)
    r.submit('fill', x=12, y=260, w=296, h=1, color=9)
    r.submit('text', x=12, baseline=276, text='Hold Start + Select for Action Tray in game', font=f12r, color=2)
    screens['m4_loading_curtain'] = _commit(r, out_dir, 'm4_loading_curtain')

    # 6. M4 ACTION TRAY — GAME TAB (2-tab bottom sheet: 320x240 overlay!)
    r = Renderer(height=OVERLAY_HEIGHT)
    r.submit('palette', colors=ui_only_pal)
    r.submit('clear', x=0, y=0, w=320, h=240)
    tray_py, tray_ph = 78, 162
    r.submit('fill', x=0, y=tray_py, w=320, h=2, color=4)
    r.submit('fill', x=0, y=tray_py + 2, w=320, h=tray_ph - 2, color=SCRIM_INDEX)
    r.submit('fill', x=8, y=tray_py + 5, w=44, h=14, color=4)
    r.submit('text', x=13, baseline=tray_py + 16, text='GAME', font=f12b, color=0)
    r.submit('text', x=61, baseline=tray_py + 16, text='INPUT', font=f12b, color=2)
    r.submit('text', x=108, baseline=tray_py + 16, text='L/R', font=f12r, color=2)
    r.submit('text', x=136, baseline=tray_py + 16, text='GAME RUNNING', font=f12b, color=5)
    r.submit('fill', x=0, y=tray_py + 21, w=320, h=1, color=9)
    tray_game_rows = [
        ('> Quick Save', '', False),
        ('  Quick Load', '', False),
        ('  Swap Tape', '< 2/2: Side 2 (TZX) >', False),
        ('  Screen FX', '< Off >', False),
        ('  Audio FX', '< Warm >', False),
        ('  Core Settings', '', False),
        ('  Return to Library', '', True),
    ]
    for row, (txt, rval, is_quit) in enumerate(tray_game_rows):
        ry = tray_py + 25 + row * 15
        sel = (row == 0)
        if sel:
            r.submit('fill', x=6, y=ry, w=308, h=14, color=1)
        fg = 0 if sel else (3 if is_quit else 1)
        fnt = f12b if sel else f12r
        atl = a12b if sel else a12r
        r.submit('text', x=12, baseline=ry + 11, text=fit_text(atl, txt, 92 if rval else 296), font=fnt, color=fg)
        if rval:
            r.submit('text', x=108, baseline=ry + 11, text=fit_text(atl, rval, 200),
                     font=fnt, color=0 if sel else 6)
    r.submit('fill', x=0, y=tray_py + 146, w=320, h=1, color=9)
    r.submit('text', x=10, baseline=tray_py + 158, text='A Select   L/R Tab   B Resume', font=f12r, color=2)
    screens['m4_action_tray'] = _commit(r, out_dir, 'm4_action_tray', background=spectrum_bg)

    # 6B. M4 ACTION TRAY — INPUT TAB (320x240 overlay!)
    r = Renderer(height=OVERLAY_HEIGHT)
    r.submit('palette', colors=ui_only_pal)
    r.submit('clear', x=0, y=0, w=320, h=240)
    r.submit('fill', x=0, y=tray_py, w=320, h=2, color=4)
    r.submit('fill', x=0, y=tray_py + 2, w=320, h=tray_ph - 2, color=SCRIM_INDEX)
    r.submit('fill', x=56, y=tray_py + 5, w=48, h=14, color=4)
    r.submit('text', x=13, baseline=tray_py + 16, text='GAME', font=f12b, color=2)
    r.submit('text', x=61, baseline=tray_py + 16, text='INPUT', font=f12b, color=0)
    r.submit('text', x=108, baseline=tray_py + 16, text='L/R', font=f12r, color=2)
    r.submit('text', x=136, baseline=tray_py + 16, text='GAME RUNNING', font=f12b, color=5)
    r.submit('fill', x=0, y=tray_py + 21, w=320, h=1, color=9)
    tray_input_rows = [
        '> Virtual Keyboard',
        '  Quick Wheel',
        '  Send: KEY 1',
        '  Send: KEY 2',
        '  Send: SPACE',
        '  Send: ENTER',
        '  Controls & Binding',
    ]
    for row, txt in enumerate(tray_input_rows):
        ry = tray_py + 25 + row * 15
        sel = (row == 0)
        if sel:
            r.submit('fill', x=6, y=ry, w=308, h=14, color=1)
        fg = 0 if sel else 1
        r.submit('text', x=12, baseline=ry + 11, text=fit_text(a12b if sel else a12r, txt, 296),
                 font=f12b if sel else f12r, color=fg)
    r.submit('fill', x=0, y=tray_py + 146, w=320, h=1, color=9)
    r.submit('text', x=10, baseline=tray_py + 158, text='A Select   L/R Tab   B Resume', font=f12r, color=2)
    screens['m4_action_tray_input'] = _commit(r, out_dir, 'm4_action_tray_input', background=spectrum_bg)

    # 7. M4 NATIVE VIRTUAL KEYBOARD (full-width bottom sheet: 320x240 overlay!)
    r = Renderer(height=OVERLAY_HEIGHT)
    r.submit('palette', colors=ui_only_pal)
    r.submit('clear', x=0, y=0, w=320, h=240)
    vkb_py, vkb_ph = 144, 96
    r.submit('fill', x=0, y=vkb_py, w=320, h=2, color=4)
    r.submit('fill', x=0, y=vkb_py + 2, w=320, h=vkb_ph - 2, color=SCRIM_INDEX)
    r.submit('text', x=10, baseline=vkb_py + 15, text='ZX KEYBOARD', font=f12b, color=4)
    r.submit('text', x=136, baseline=vkb_py + 15, text='[CS]', font=f12b, color=9)
    r.submit('text', x=174, baseline=vkb_py + 15, text='[SS]', font=f12b, color=9)
    r.submit('text', x=268, baseline=vkb_py + 15, text='B Back', font=f12r, color=2)
    r.submit('fill', x=0, y=vkb_py + 20, w=320, h=1, color=9)
    vkb_rows = [
        '  1    2    3    4    5    6    7    8    9    0  ',
        '  Q    W    E    R    T    Y    U    I    O    P  ',
        '  A    S    D    F    G    H    J    K    L   ENT ',
        ' CS    Z    X    C    V    B    N    M   SS   SPC ',
    ]
    for ri, rtxt in enumerate(vkb_rows):
        ry = vkb_py + 24 + ri * 14
        r.submit('text', x=10, baseline=ry + 11, text=rtxt, font=f12r, color=1)
    r.submit('fill', x=11, y=vkb_py + 38, w=28, h=13, color=4)
    r.submit('text', x=10, baseline=vkb_py + 49, text='  Q  ', font=f12b, color=0)
    r.submit('fill', x=0, y=vkb_py + 81, w=320, h=1, color=9)
    r.submit('text', x=10, baseline=vkb_py + 92, text='A Key   X Caps   Y Sym   B Tray', font=f12r, color=2)
    screens['m4_vkb'] = _commit(r, out_dir, 'm4_vkb', background=spectrum_bg)

    # 8. M4 CONTROLS & PRESETS VIEW (320x288)
    r = Renderer()
    r.submit('palette', colors=ui_only_pal)
    r.submit('fill', x=0, y=0, w=320, h=288, color=1)
    r.submit('fill', x=0, y=0, w=4, h=288, color=4)
    r.submit('text', x=14, baseline=24, text='CONTROLS', font=f14b, color=0)
    r.submit('text', x=166, baseline=24, text='Saved', font=f12b, color=5)
    ctrl_rows = [
        ('Preset', '< Kempston >'),
        ('Menu Shortcut', '< Start (hold) >'),
        ('Keyboard', '< Select (hold) >'),
        ('Quick Wheel', '< L + R >'),
        ('Up', 'Kemp Up'),
        ('Down', 'Kemp Down'),
        ('Left', 'Kemp Left'),
        ('Right', 'Kemp Right'),
        ('A', 'Kemp Fire 1'),
        ('B', 'Kemp Fire 2'),
    ]
    for idx, (k, v) in enumerate(ctrl_rows):
        ry = 40 + idx * 21
        sel = (idx == 0)
        if sel:
            r.submit('fill', x=12, y=ry, w=296, h=19, color=0)
        r.submit('text', x=18, baseline=ry + 14, text=k, font=f12b if sel else f12r, color=1 if sel else 0)
        r.submit('fill', x=102, y=ry + 9, w=12, h=2, color=6)
        r.submit('text', x=120, baseline=ry + 14, text=fit_text(a12b if sel else a12r, v, 182),
                 font=f12b if sel else f12r, color=4 if sel else 11)
    r.submit('fill', x=14, y=260, w=292, h=1, color=10)
    r.submit('text', x=14, baseline=276, text='A Edit  X Reset  Y Save  B Back', font=f12r, color=0)
    screens['m4_controls'] = _commit(r, out_dir, 'm4_controls')

    # 9. M4 SINGLE-BUTTON BINDING EDITOR (320x288)
    r = Renderer()
    r.submit('palette', colors=ui_only_pal)
    r.submit('fill', x=0, y=0, w=320, h=288, color=1)
    r.submit('fill', x=0, y=0, w=4, h=288, color=4)
    r.submit('text', x=14, baseline=26, text='BIND POCKET: A', font=f14b, color=0)
    bind_rows = [
        ('Type', '< Kempston >'),
        ('Output', '< Fire1 >'),
        ('Modifiers', 'N/A'),
        ('Behavior', '< Hold >'),
    ]
    for f, (k, v) in enumerate(bind_rows):
        ry = 58 + f * 32
        sel = (f == 1)
        if sel:
            r.submit('fill', x=12, y=ry, w=296, h=24, color=0)
        r.submit('text', x=18, baseline=ry + 17, text=k, font=f12b if sel else f12r, color=1 if sel else 0)
        r.submit('fill', x=110, y=ry + 11, w=16, h=2, color=6)
        r.submit('text', x=132, baseline=ry + 17, text=v, font=f12b if sel else f12r, color=4 if sel else 11)
    r.submit('text', x=14, baseline=214, text='Kemp Fire 1', font=f12r, color=11)
    r.submit('fill', x=14, y=260, w=292, h=1, color=10)
    r.submit('text', x=14, baseline=276, text='A Apply   Left/Right Change   B Cancel', font=f12r, color=0)
    screens['m4_binding'] = _commit(r, out_dir, 'm4_binding')

    # 10. M4 NATIVE CORE SETTINGS (320x288, incl. Audio FX)
    r = Renderer()
    r.submit('palette', colors=ui_only_pal)
    r.submit('fill', x=0, y=0, w=320, h=288, color=1)
    r.submit('fill', x=0, y=0, w=4, h=288, color=5)
    r.submit('text', x=14, baseline=22, text='CORE SETTINGS', font=f14b, color=0)
    r.submit('text', x=174, baseline=22, text='Global Defaults', font=f12r, color=11)
    set_rows = [
        ('Border Mode', '< Bordered >'),
        ('Fast Tape Load', '< On >'),
        ('Tape Sound', '< On >'),
        ('CPU Speed', '< Original >'),
        ('PSG Chip', '< YM2149 >'),
        ('PSG Stereo', '< ABC >'),
        ('Stereo Mix', '< None >'),
        ('Audio FX', '< Warm >'),
        ('Edit Scope', '< Global >'),
        ('Tape Action', 'Pause / Resume'),
        ('Reset Core', 'Warm Reset'),
    ]
    for i, (k, v) in enumerate(set_rows):
        ry = 36 + i * 20
        sel = (i == 7)
        if sel:
            r.submit('fill', x=12, y=ry, w=296, h=18, color=0)
        r.submit('text', x=18, baseline=ry + 13, text=k, font=f12b if sel else f12r, color=1 if sel else 0)
        r.submit('text', x=150, baseline=ry + 13, text=v, font=f12b if sel else f12r, color=4 if sel else 11)
    r.submit('fill', x=14, y=260, w=292, h=1, color=10)
    r.submit('text', x=14, baseline=276, text='Left/Right Edit  A Trigger  B Back', font=f12r, color=0)
    screens['m4_core_settings'] = _commit(r, out_dir, 'm4_core_settings')

    # 11. M4 CONFIRM STOP GAME -> LIBRARY (320x288)
    r = Renderer()
    r.submit('palette', colors=ui_only_pal)
    r.submit('fill', x=0, y=0, w=320, h=288, color=1)
    r.submit('fill', x=0, y=0, w=4, h=288, color=3)
    r.submit('text', x=16, baseline=26, text='END SESSION', font=f12b, color=3)
    r.submit('text', x=16, baseline=74, text='Return to Library?', font=f20b, color=0)
    r.submit('text', x=16, baseline=108, text='Current ZX Spectrum session will end.', font=f12r, color=11)
    r.submit('fill', x=16, y=152, w=252, h=26, color=0)
    r.submit('text', x=24, baseline=169, text='A  Stop Game & Open Library', font=f12b, color=1)
    r.submit('fill', x=16, y=260, w=288, h=1, color=10)
    r.submit('text', x=16, baseline=276, text='B  Keep Playing', font=f12r, color=0)
    screens['m4_confirm_stop'] = _commit(r, out_dir, 'm4_confirm_stop')

    # 12. M6 LOAD ERROR SCREEN (320x288)
    r = Renderer()
    r.submit('palette', colors=cover_colors)
    r.submit('fill', x=0, y=0, w=320, h=288, color=0)
    r.submit('expand_mono', x=12, y=10, w=sprite['width'], h=sprite['height'],
             stride=sprite['stride'], bitmap=sprite['bitmap'], color=3)
    for i in range(4):
        r.submit('fill', x=12 + i * 16, y=34, w=16, h=3, color=3 + i)
    r.submit('fill', x=12, y=76, w=80, h=104, color=8)
    r.submit('blit', x=12 + (80 - tw) // 2, y=76 + (104 - th) // 2, w=tw, h=th, pixels=cover_pix)
    r.submit('text', x=108, baseline=92, text='LOAD FAILED', font=f12b, color=3)
    r.submit('text', x=108, baseline=120, text=fit_text(a14b, sel_game['title'], 198), font=f14b, color=1)
    r.submit('text', x=108, baseline=148, text='SD media read failed', font=f12b, color=4)
    r.submit('text', x=108, baseline=172, text=fit_text(a12r, 'Check SD card or re-sync title', 198), font=f12r, color=2)
    r.submit('fill', x=108, y=216, w=140, h=3, color=3)
    r.submit('fill', x=12, y=260, w=296, h=1, color=9)
    r.submit('text', x=12, baseline=276, text='A Retry   B Back to Library', font=f12r, color=1)
    screens['m6_load_error'] = _commit(r, out_dir, 'm6_load_error')

    # 13. M6 PER-GAME SETTINGS OVERRIDES (320x288, incl. Audio FX)
    r = Renderer()
    r.submit('palette', colors=ui_only_pal)
    r.submit('fill', x=0, y=0, w=320, h=288, color=1)
    r.submit('fill', x=0, y=0, w=4, h=288, color=7)
    r.submit('text', x=14, baseline=22, text='GAME SETTINGS', font=f14b, color=7)
    r.submit('text', x=162, baseline=22, text=fit_text(a12r, sel_game['title'], 146), font=f12r, color=11)
    gset_rows = [
        ('Border Mode', 'Global (Bordered)', False),
        ('Fast Tape Load', '< Off >', True),
        ('Tape Sound', 'Global (On)', False),
        ('CPU Speed', 'Global (Original)', False),
        ('PSG Chip', 'Global (YM2149)', False),
        ('PSG Stereo', 'Global (ABC)', False),
        ('Stereo Mix', 'Global (None)', False),
        ('Audio FX', '< Warm >', True),
        ('Machine Model', '< 48K >', True),
    ]
    for i, (k, v, ovr) in enumerate(gset_rows):
        ry = 36 + i * 20
        sel = (i == 1)
        if sel:
            r.submit('fill', x=12, y=ry, w=296, h=18, color=0)
        vcol = 4 if sel else (7 if ovr else 11)
        r.submit('text', x=18, baseline=ry + 13, text=k, font=f12b if sel else f12r, color=1 if sel else 0)
        r.submit('text', x=150, baseline=ry + 13, text=v, font=f12b if sel else f12r, color=vcol)
    r.submit('fill', x=14, y=260, w=292, h=1, color=10)
    r.submit('text', x=14, baseline=276, text='Left/Right Edit  X Reset  B Back', font=f12r, color=0)
    screens['m6_game_settings'] = _commit(r, out_dir, 'm6_game_settings')

    # ---- M6: 8-WAY QUICK-KEY RADIAL OVERLAY (3x3 COMPASS IN 320x240) ----
    r = Renderer(height=OVERLAY_HEIGHT)
    r.submit('palette', colors=ui_only_pal)
    r.submit('clear', x=0, y=0, w=320, h=240)
    px, py, pw, ph = 22, 33, 276, 174
    r.submit('fill', x=px, y=py, w=pw, h=2, color=4)
    r.submit('fill', x=px, y=py + 2, w=pw, h=ph - 2, color=SCRIM_INDEX)
    r.submit('text', x=px + 8, baseline=py + 16, text='QUICK WHEEL', font=f12b, color=6)
    r.submit('text', x=px + 102, baseline=py + 16, text=fit_text(a12r, sel_game['title'], pw - 110), font=f12r, color=2)
    r.submit('fill', x=px, y=py + 21, w=pw, h=1, color=9)
    compass = [
        [('NW', 'SYM'), ('N', '1'), ('NE', '2')],
        [('W', 'CAPS'), None, ('E', '3')],
        [('SW', 'ENTER'), ('S', 'SPACE'), ('SE', '4')],
    ]
    col_w, cell_h, gap = (pw - 24) // 3, 36, 4
    gx0, gy0 = px + 8, py + 26
    for row_idx in range(3):
        for col_idx in range(3):
            cx = gx0 + col_idx * (col_w + gap)
            cy = gy0 + row_idx * (cell_h + gap)
            cell = compass[row_idx][col_idx]
            if cell is None:
                r.submit('fill', x=cx, y=cy, w=col_w, h=cell_h, color=0)
                r.submit('fill', x=cx, y=cy, w=col_w, h=2, color=6)
                r.submit('text', x=cx + 6, baseline=cy + 15, text='N', font=f12b, color=2)
                r.submit('text', x=cx + 6, baseline=cy + 30, text='1', font=f12b, color=4)
                continue
            d_lbl, k_lbl = cell
            sel = (d_lbl == 'N')
            if sel:
                r.submit('fill', x=cx, y=cy, w=col_w, h=cell_h, color=1)
            else:
                r.submit('fill', x=cx, y=cy, w=col_w, h=cell_h, color=8)
                r.submit('fill', x=cx, y=cy, w=col_w, h=1, color=9)
            r.submit('text', x=cx + 5, baseline=cy + 13, text=d_lbl, font=f12r, color=7 if sel else 2)
            r.submit('text', x=cx + 5, baseline=cy + 29, text=k_lbl, font=f12b if sel else f12r, color=0 if sel else 1)
    r.submit('fill', x=px, y=py + ph - 19, w=pw, h=1, color=9)
    r.submit('text', x=px + 8, baseline=py + ph - 6, text='A Send   D-Pad Aim   B/L Close', font=f12r, color=2)
    screens['m6_radial_overlay'] = _commit(r, out_dir, 'm6_radial_overlay', background=spectrum_bg)

    # ---- FULL-SCREEN 320x288 COLD BOOT SPLASH (SDKSPL1 / slot 0x1007) ----
    import build_boot_splash
    splash_bin = ROOT / 'assets/branding/splash.bin'
    splash_pal224, splash_pix = build_boot_splash.decode_splash_bin(splash_bin.read_bytes())
    r = Renderer()
    r.submit('palette', colors=UI_PALETTE_32 + splash_pal224)
    for y in range(0, HEIGHT, 16):
        row_slice = splash_pix[y * WIDTH : (y + 16) * WIDTH]
        r.submit('blit', x=0, y=y, w=WIDTH, h=16, pixels=row_slice)
    screens['boot_splash'] = _commit(r, out_dir, 'boot_splash')

    input_files = [
        fixture / 'index.bin',
        fixture / 'artwork.bin',
        fontroot / 'wordmark-sprite.bin',
        fontroot / 'tamzen-12-regular.bin',
        fontroot / 'tamzen-12-bold.bin',
        fontroot / 'tamzen-14-bold.bin',
        fontroot / 'tamzen-20-bold.bin',
        splash_bin,
        Path(__file__),
    ]
    inputs_sha = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in input_files}

    manifest = {
        'qualification': 'host golden preview (M2 visual-review); hardware photos remain authoritative for Pocket gamma',
        'dimensions': [WIDTH, HEIGHT],
        'queueLimit': 64,
        'coreFonts': ['wordmark-sprite.bin', 'tamzen-12-regular.bin', 'tamzen-12-bold.bin', 'tamzen-14-bold.bin', 'tamzen-20-bold.bin'],
        'inputsSHA256': inputs_sha,
        'screens': screens,
    }
    (out_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'screens': list(screens), 'out': _rel(out_dir)}))
    return manifest


def golden_library():
    return build_visual_review()


if __name__ == '__main__':
    build_visual_review()
