#!/usr/bin/env python3
"""Compare complete hardware-rendered status frames against decoded font pixels."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from PIL import Image
from font_atlas import decode

ROOT = Path(__file__).resolve().parents[1]


def font_rows(atlas):
    rows = bytearray(1536)
    for cp in range(128):
        image, advance, bx, by = atlas['glyphs'][cp if 32 <= cp < 127 else 32]
        if advance != 6:
            raise ValueError('Diagnostic cell advance changed')
        for gy in range(image.height):
            for gx in range(image.width):
                x, y = gx + bx, gy + atlas['ascent'] + by
                if image.getpixel((gx, gy)):
                    if not (0 <= x < 6 and 0 <= y < 12):
                        raise ValueError('Glyph clipped')
                    rows[cp * 12 + y] |= 1 << x
    return rows


def expected_frame(atlas, state, error, ticket, count):
    image = Image.new('RGB', (320, 240), '#101820')
    lines = {0: 'SPECTRUMDECK DIAGNOSTIC', 2: ['IDLE', 'LOADING CATALOG',
             'READING PAGE', 'READY', 'DRAINING TRANSFER', 'ERROR - RETRY AVAILABLE',
             'CANCELED'][state], 4: f'ERROR {error:02X}', 5: f'TICKET {ticket:08X}',
             6: f'BYTES {count:04X}', 8: 'A: LOAD / RETRY', 9: 'B: CANCEL'}
    # Oracle draws original decoded bitmap/bearings, not the generated ROM.
    for line, text in lines.items():
        for column, ch in enumerate(text):
            glyph, _, bx, by = atlas['glyphs'][ord(ch)]
            for gy in range(glyph.height):
                for gx in range(glyph.width):
                    if glyph.getpixel((gx, gy)):
                        image.putpixel((8 + column * 8 + bx + gx,
                                        16 + line * 16 + 2 + atlas['ascent'] + by + gy),
                                       (230, 237, 243))
    return image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--frame-negative', action='store_true')
    args = parser.parse_args()
    out = ROOT / 'build' / ('companion-diagnostic-display-negative' if args.frame_negative else 'companion-diagnostic-display-test')
    out.mkdir(parents=True, exist_ok=True)
    names = ['src/fpga/core/companion_diagnostic_display.sv',
             'src/fpga/core/companion_diagnostic_raster.sv', 'src/fpga/core/cdc_mailbox.sv',
             'tests/tb_companion_diagnostic_display.sv', 'tools/test_companion_diagnostic_display.py',
             'tools/font_atlas.py', 'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin',
             'assets/fonts/spectrumdeck-v1/Tamzen-LICENSE.txt']
    atlas = decode((ROOT / names[6]).read_bytes())
    rows = font_rows(atlas)
    (out / 'font.hex').write_text(''.join(f'{b:02x}\n' for b in rows))
    shutil.copyfile(ROOT / names[7], out / 'Tamzen-LICENSE.txt')
    text = (ROOT / names[0]).read_text()
    if args.frame_negative:
        text = text.replace('.dst_ready(frame_start)', ".dst_ready(1'b1)")
        text = text.replace('status_valid && frame_start', 'status_valid')
    generated = out / 'display-at-run.sv'; generated.write_text(text)
    fixture = out / 'fixture-at-run.sv'; fixture.write_bytes((ROOT / names[3]).read_bytes())
    command = ['iverilog', '-g2012', '-s', 'tb_companion_diagnostic_display', '-o', 'test.vvp',
               str(generated), str(ROOT / names[1]), str(ROOT / names[2]), str(fixture)]
    run = subprocess.run(command, cwd=out, capture_output=True, text=True, timeout=60)
    (out / 'compile.log').write_text(run.stdout + run.stderr)
    if run.returncode: raise SystemExit(run.stdout + run.stderr)
    run = subprocess.run(['vvp', 'test.vvp'], cwd=out, capture_output=True, text=True, timeout=60)
    (out / 'run.log').write_text(run.stdout + run.stderr)
    if args.frame_negative:
        if not run.returncode or 'status changed within frame' not in run.stdout:
            raise SystemExit('Frame counterexample missed: ' + run.stdout + run.stderr)
    else:
        if run.returncode or 'PASS diagnostic display' not in run.stdout:
            raise SystemExit(run.stdout + run.stderr)
        pixels = (out / 'pixels.hex').read_text().splitlines()
        if len(pixels) != 230400: raise ValueError('Wrong active pixel count')
        for index, values in enumerate([(0, 0, 0, 0), (3, 0, 0x12345678, 65), (5, 7, 0x89abcdef, 256)]):
            oracle = expected_frame(atlas, *values)
            actual = Image.new('RGB', (320, 240))
            colors = [tuple(bytes.fromhex(p)) for p in pixels[index*76800:(index+1)*76800]]
            actual.putdata(colors)
            if actual.tobytes() != oracle.tobytes():
                actual.save(out / f'failed-frame-{index}.png')
                oracle.save(out / f'expected-frame-{index}.png')
                raise ValueError(f'Glyph oracle mismatch frame {index}')
            actual.save(out / f'frame-{index}.png')
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    result = {'state': 'expected-counterexample' if args.frame_negative else 'passed',
              'result': run.stdout.strip(), 'sourceSHA256': {n: sha(ROOT/n) for n in names},
              'generatedSHA256': sha(generated), 'fixtureSHA256': sha(fixture),
              'fontSHA256': sha(out/'font.hex'),
              'frames': {p.name: sha(p) for p in out.glob('frame-*.png')},
              'tools': {n: sha(Path(shutil.which(n))) for n in ['iverilog', 'vvp']},
              'qualification': 'Three complete ideal-clock status frames, independent decoded Tamzen bitmap oracle, actual 96-bit cdc_mailbox/frame-boundary publication, registered glyph read and aligned output. No CPU/bus/application/pad/fulltop integration or physical CDC/PLL/timing/packing/APF scaler/Pocket qualification; one status publication per frame, joint reset contract remains.'}
    evidence = ROOT / 'research/companion/diagnostic-target' / ('display-negative-results.json' if args.frame_negative else 'display-results.json')
    evidence.write_text(json.dumps(result, indent=2)+'\n')
    print(run.stdout.strip())


if __name__ == '__main__': main()
