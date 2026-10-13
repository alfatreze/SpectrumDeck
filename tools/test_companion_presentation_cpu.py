#!/usr/bin/env python3
"""Actual Pico presentation bus, coherent typed pad, status mailbox and raster."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from PIL import Image
from font_atlas import decode
from test_companion_diagnostic_display import font_rows, expected_frame
from build_firmware import write_hex, check_reset_vector

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--type-negative',action='store_true');args=parser.parse_args()
    out=ROOT/'build'/('companion-presentation-cpu-negative' if args.type_negative else 'companion-presentation-cpu-test')
    out.mkdir(parents=True,exist_ok=True)
    names=['src/fpga/core/companion_presentation_bus.sv','src/fpga/core/companion_diagnostic_pad.sv',
           'src/fpga/core/companion_diagnostic_display.sv','src/fpga/core/companion_diagnostic_raster.sv',
           'src/fpga/core/cdc_mailbox.sv','src/fpga/core/picovr32/picorv32.v','src/fpga/core/sprom.v',
           'tests/tb_companion_presentation_cpu.sv','tests/firmware_presentation_probe.S',
           'src/firmware/system.ld','src/companion/diagnostic_presentation_registers.h',
           'tools/test_companion_presentation_cpu.py','tools/test_companion_diagnostic_display.py',
           'tools/font_atlas.py','tools/build_firmware.py','assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin',
           'assets/fonts/spectrumdeck-v1/Tamzen-LICENSE.txt','tests/tb_companion_presentation_bus.sv']
    llvm=Path('/opt/homebrew/opt/llvm/bin')
    clang=llvm/'clang';lld=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld';objcopy=llvm/'llvm-objcopy';nm=llvm/'llvm-nm'
    commands=[[str(clang),'--target=riscv32','-march=rv32i','-mno-relax','-c',str(ROOT/names[8]),'-o',str(out/'probe.o')],
              [str(lld),'--no-relax','-T',str(ROOT/names[9]),str(out/'probe.o'),'-o',str(out/'probe.elf')],
              [str(objcopy),'--output-target=binary',str(out/'probe.elf'),str(out/'probe.bin')]]
    logs=[]
    for command in commands:
        run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
        logs.append(run.stdout+run.stderr);(out/'firmware.log').write_text(''.join(logs))
        if run.returncode:raise SystemExit(run.stdout+run.stderr)
    check_reset_vector(out/'probe.elf',str(nm));write_hex(out/'probe.bin',out/'probe.hex',capacity=4096)
    atlas=decode((ROOT/names[15]).read_bytes())
    (out/'font.hex').write_text(''.join(f'{b:02x}\n' for b in font_rows(atlas)))
    shutil.copyfile(ROOT/names[16],out/'Tamzen-LICENSE.txt')
    unit_result=None
    if not args.type_negative:
        unit_fixture=out/'bus-fixture-at-run.sv';unit_fixture.write_bytes((ROOT/names[17]).read_bytes())
        unit=subprocess.run(['iverilog','-g2012','-s','tb_companion_presentation_bus','-o',str(out/'bus.vvp'),
                             str(ROOT/names[0]),str(unit_fixture)],cwd=ROOT,capture_output=True,text=True)
        (out/'bus-compile.log').write_text(unit.stdout+unit.stderr)
        if unit.returncode:raise SystemExit(unit.stdout+unit.stderr)
        unit=subprocess.run(['vvp',str(out/'bus.vvp')],cwd=out,capture_output=True,text=True,timeout=60)
        (out/'bus-run.log').write_text(unit.stdout+unit.stderr)
        if unit.returncode or 'PASS presentation bus' not in unit.stdout:raise SystemExit(unit.stdout+unit.stderr)
        unit_result=unit.stdout.strip()
    pad_text=(ROOT/names[1]).read_text()
    if args.type_negative:
        anchor='sampled_key<=payload;'
        if pad_text.count(anchor)!=1:raise ValueError('Pad negative anchor drift')
        pad_text=pad_text.replace(anchor,"sampled_key<={16'd0,payload[15:0]};")
    pad=out/'pad-at-run.sv';pad.write_text(pad_text)
    fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/names[7]).read_bytes())
    run=subprocess.run(['iverilog','-g2012','-s','tb_companion_presentation_cpu','-o',str(out/'test.vvp'),
                        str(ROOT/names[0]),str(pad),*[str(ROOT/n) for n in names[2:7]],str(fixture)],
                       cwd=ROOT,capture_output=True,text=True)
    (out/'compile.log').write_text(run.stdout+run.stderr)
    if run.returncode:raise SystemExit(run.stdout+run.stderr)
    run=subprocess.run(['vvp',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=60)
    (out/'run.log').write_text(run.stdout+run.stderr)
    if args.type_negative:
        if not run.returncode or 'CPU presentation observer failed deadbeef' not in run.stdout:
            raise SystemExit('Pad type counterexample missed: '+run.stdout+run.stderr)
    else:
        if run.returncode or 'PASS CPU presentation' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
        pixels=(out/'pixels.hex').read_text().splitlines()
        if len(pixels)!=230400:raise ValueError('Pixel count')
        for index,values in enumerate([(0,0,0,0),(3,0,0x12345678,65),(5,7,0x89abcdef,256)]):
            oracle=expected_frame(atlas,*values);actual=Image.new('RGB',(320,240))
            actual.putdata([tuple(bytes.fromhex(p)) for p in pixels[index*76800:(index+1)*76800]])
            actual.save(out/f'frame-{index}.png')
            if actual.tobytes()!=oracle.tobytes():raise ValueError(f'CPU glyph oracle {index}')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    evidence={'state':'expected-counterexample' if args.type_negative else 'passed','result':run.stdout.strip(),'busGuardResult':unit_result,
              'sourceSHA256':{n:sha(ROOT/n) for n in names},'probeBytes':(out/'probe.bin').stat().st_size,
              'generatedSHA256':{p.name:sha(p) for p in [pad,fixture,out/'font.hex',out/'probe.elf',out/'probe.bin',out/'probe.hex']},
              'frames':{p.name:sha(p) for p in out.glob('frame-*.png')},
              'tools':{str(p):sha(p) for p in [clang,lld,objcopy,nm,Path(shutil.which('iverilog')),Path(shutil.which('vvp'))]},
              'qualification':'Actual Pico RV32I assembly probe/synchronous original sprom, synthetic50000100 presentation decode, complete typed modeled APF receiver word through actual32bit CDC, registered bus and actual status mailbox/raster/glyph read. Three complete frames independently checked. No linked C/application/APF transport/pad electrical receiver/fulltop/device or physical reset/CDC/PLL/timing/packing qualification. Joint reset and stable/coherent APF pad word contract required; taps while stopped/coalesced are not preserved.'}
    target=ROOT/'research/companion/diagnostic-target'/('presentation-cpu-negative-results.json' if args.type_negative else 'presentation-cpu-results.json')
    target.write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())


if __name__=='__main__':main()
