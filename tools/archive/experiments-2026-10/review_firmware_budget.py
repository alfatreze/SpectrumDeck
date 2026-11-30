#!/usr/bin/env python3
"""Isolated combined firmware sizing; never overwrites production firmware.hex.

All module code is retained (no section garbage collection). A larger diagnostic
linker region reveals required ROM size without enlarging FPGA memory. This is
not boot-path integration or an executable/packaged release.
"""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
LLVM = Path('/opt/homebrew/opt/llvm/bin')
SOURCES = ['src/firmware/main.c', 'src/firmware/start.S',
           'src/companion/boot_session.c', 'src/companion/catalog_reader.c',
           'src/companion/controls_launch.c', 'src/companion/freestanding_memory.c']


def main():
    out = ROOT/'build/firmware-budget'
    out.mkdir(parents=True, exist_ok=True)
    clang = os.environ.get('SPECTRUMDECK_CLANG', str(LLVM/'clang'))
    lld = os.environ.get('SPECTRUMDECK_LLD', str(ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld'))
    inputs = [ROOT/s for s in SOURCES]
    inputs += sorted((ROOT/'src/firmware').glob('*.h'))
    inputs += sorted((ROOT/'src/companion').glob('*.h'))
    inputs += [ROOT/'src/firmware/system.ld']
    before = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    production_hex_before = hashlib.sha256((ROOT/'src/firmware/firmware.hex').read_bytes()).hexdigest()
    commands = []
    objects = []
    for source in SOURCES:
        obj = out/(Path(source).stem+'.o')
        command = [clang, '--target=riscv32', '-march=rv32imc', '-mno-relax', '-Wall', '-Werror']
        if source.endswith('.c'):
            command += ['-std=c99', '-Os', '-fno-inline', '-fstack-usage']
            if '/companion/' in source:
                command += ['-ffreestanding', '-fno-builtin']
        command += ['-c', str(ROOT/source), '-o', str(obj)]
        commands.append(command)
        subprocess.run(command, check=True)
        objects.append(obj)
    # Diagnostic region is deliberately larger, to measure overflow rather than
    # rely on a failed real-ROM link. No production linker/source is changed.
    ldtext = (ROOT/'src/firmware/system.ld').read_text()
    expected = 'LENGTH = 16K'
    if ldtext.count(expected) != 2:
        raise RuntimeError('Unexpected production memory allocation')
    diagnostic = out/'diagnostic.ld'
    diagnostic.write_text(ldtext.replace(expected, 'LENGTH = 128K', 1))
    report = {'builtAtUTC': datetime.now(timezone.utc).isoformat(), 'sourceSHA256': before,
              'tools':{name:subprocess.check_output([executable,'--version'],text=True).splitlines()[0] for name,executable in [('clang',clang),('lld',lld),('nm',str(LLVM/'llvm-nm'))]},
              'qualification':'Size/link feasibility only; no production call paths, APF or Pocket qualification',
              'productionROMBytes':16384, 'productionRAMBytes':16384,
              'commands':commands, 'scenarios':{}}
    for name, selected in [('baseline',objects[:2]), ('with-boot',objects[:3]),
                           ('with-catalog',objects[:4]+objects[-1:]), ('with-controls',objects)]:
        elf = out/(name+'.elf')
        command = [lld,'--no-relax','-T',str(diagnostic),*[str(o) for o in selected],
                   '-o',str(elf), '-Map='+str(out/(name+'.map'))]
        result = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        record = {'linkReturnCode':result.returncode, 'command':command, 'diagnostic':result.stderr}
        if result.returncode == 0:
            symbols = {}
            for line in subprocess.check_output([str(LLVM/'llvm-nm'), '--defined-only', str(elf)],text=True).splitlines():
                fields=line.split()
                if len(fields)==3: symbols[fields[2]]=int(fields[0],16)
            sections = subprocess.check_output([str(LLVM/'llvm-size'), '-A', str(elf)],text=True)
            sizes={}
            for line in sections.splitlines():
                fields=line.split()
                if len(fields)==3 and fields[0].startswith('.'):
                    sizes[fields[0]]=int(fields[1])
            text=sizes.get('.text',0); data=sizes.get('.data',0)
            ram=symbols['_bss_end']-0x10000000
            if symbols.get('_start')!=0: raise RuntimeError('Reset vector changed')
            undefined=subprocess.check_output([str(LLVM/'llvm-nm'), '-u', str(elf)],text=True)
            if undefined.strip(): raise RuntimeError('Unresolved linked symbols')
            record.update(sections=sizes, romLoadBytes=text+data, staticRAMBytes=ram,
                          romHeadroomBytes=16384-text-data, ramBeforeStackBytes=16384-ram,
                          fitsROM=text+data<=16384, elfSHA256=hashlib.sha256(elf.read_bytes()).hexdigest())
        # Exercise the unchanged production linker as well. Overflow failures
        # are required evidence, not silently treated as successful builds.
        capacity_command = [lld,'--no-relax','-T',str(ROOT/'src/firmware/system.ld'),
                            *[str(o) for o in selected],'-o',str(out/(name+'-16k.elf'))]
        capacity_result = subprocess.run(capacity_command,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        record['productionLinkReturnCode']=capacity_result.returncode
        record['productionLinkDiagnostic']=capacity_result.stderr
        if result.returncode==0:
            if record['fitsROM'] != (capacity_result.returncode==0):
                raise RuntimeError('Measured capacity differs from production linker result')
        report['scenarios'][name]=record
    layout = out/'layout.c'
    types = {'boot_session':'sd_boot_session', 'boot_ticket':'sd_boot_ticket',
             'catalog':'sd_catalog', 'mount':'sd_catalog_mount',
             'page':'sd_catalog_page', 'cache':'sd_catalog_page_cache',
             'release':'sd_catalog_release', 'controls':'sd_controls_launch'}
    layout.write_text('#include "boot_session.h"\n#include "catalog_reader.h"\n#include "controls_launch.h"\n' +
                      ''.join('const unsigned char sd_size_'+name+'[sizeof('+typ+')] = {0};\n' for name,typ in types.items()))
    subprocess.run([clang,'--target=riscv32','-march=rv32imc','-Os','-I'+str(ROOT/'src/companion'),
                    '-c',str(layout),'-o',str(out/'layout.o')],check=True)
    symbols=subprocess.check_output([str(LLVM/'llvm-nm'),'-S','--defined-only',str(out/'layout.o')],text=True)
    layout_sizes={}
    for line in symbols.splitlines():
        fields=line.split()
        if len(fields)==4 and fields[3].startswith('sd_size_'):
            layout_sizes[fields[3][8:]]=int(fields[1],16)
    if set(layout_sizes)!=set(types): raise RuntimeError('Incomplete target layout measurement')
    report['targetStructureBytes']=layout_sizes
    # Explicit illustrative allocation, not production RAM or high-water proof.
    objects = ['boot_session','boot_ticket','catalog','mount','page','cache','release','controls']
    report['illustrativeWorkingStateBytes']=sum(layout_sizes[n] for n in objects)
    report['contiguousControlBufferLimitBytes']=16384
    report['illustrativeRAMBeforeStackBytes']=report['scenarios']['baseline']['staticRAMBytes'] + report['illustrativeWorkingStateBytes'] + 16384
    report['stackUsage']={p.name:p.read_text() for p in out.glob('*.su')}
    report['limits']=['Baseline allocation remains 16KiB ROM and RAM',
                     'Combined module code retained but not called from main',
                     'No companion state/buffer objects allocated; budget those separately',
                     'Per-function stack reports do not prove whole-program high water',
                     'Missing runtime helpers are recorded as link failures, never stubbed to force success']
    after={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    if before!=after or production_hex_before!=hashlib.sha256((ROOT/'src/firmware/firmware.hex').read_bytes()).hexdigest():
        raise RuntimeError('Production inputs changed during isolated probe')
    report['productionInputsUnchanged']=True
    dest=ROOT/'research/companion/firmware-budget';dest.mkdir(parents=True,exist_ok=True)
    (dest/'review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:{x:v for x,v in r.items() if x in ('linkReturnCode','romLoadBytes','staticRAMBytes','fitsROM','romHeadroomBytes','ramBeforeStackBytes','diagnostic')} for k,r in report['scenarios'].items()},indent=2))


if __name__=='__main__':main()
