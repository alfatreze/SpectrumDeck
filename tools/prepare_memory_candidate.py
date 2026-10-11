#!/usr/bin/env python3
"""Prepare an isolated 32KiB supervisor resource experiment, never a release.

Production source and initializer are hashed before/after. The candidate retains
all companion module code and allocates illustrative working state, but native
main does not call those modules. Map results cannot qualify launcher behavior.
"""
import argparse, hashlib, json, shutil, subprocess, tarfile, tempfile
from datetime import datetime, timezone
from pathlib import Path
from build_firmware import check_reset_vector, write_hex
from review_firmware_budget import SOURCES, LLVM
from test_firmware_startup import run
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--label',default='memory32k')
    args=parser.parse_args()
    if not args.label or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in args.label):parser.error('Use a lowercase alphanumeric/hyphen label')
    if args.label!='memory32k' and (ROOT/'research/companion'/args.label/'preparation.json').exists():parser.error('Evidence label already exists; preserve earlier preparation')
    subprocess.run(['python3',str(ROOT/'tools/export_quartus_input.py')],check=True)
    base=json.loads((ROOT/'build/quartus-input-manifest.json').read_text())
    before=base['sourceSHA256']
    candidate=Path(tempfile.mkdtemp(prefix='spectrumdeck-memory32k-20261011.',dir=ROOT/'build'))
    for name,digest in before.items():
        src=ROOT/name
        if sha(src)!=digest:raise RuntimeError('Base input changed: '+name)
        dst=candidate/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
    core=candidate/'src/fpga/core/core_top.sv'
    raw=core.read_bytes()
    for old,new in [(b'sprom #(\r\n    .aw(12),',b'sprom #(\r\n    .aw(13),'),(b'spram #(\r\n          .aw(12),',b'spram #(\r\n          .aw(13),')]:
        if raw.count(old)!=1:raise RuntimeError('Unexpected supervisor memory instantiation')
        raw=raw.replace(old,new)
    core.write_bytes(raw)
    linker=candidate/'src/firmware/system.ld';text=linker.read_text()
    if text.count('LENGTH = 16K')!=2:raise RuntimeError('Unexpected production allocation')
    linker.write_text(text.replace('LENGTH = 16K','LENGTH = 32K'))
    build=candidate/'build/memory-probe';build.mkdir(parents=True)
    # Target types rather than host sizeof; allocation is illustrative, not integration.
    allocation=candidate/'src/companion/resource_probe.c'
    allocation.write_text('''/* SPDX-License-Identifier: MIT */
/* Sizing experiment only: native main does not consume this state. */
#include "boot_session.h"
#include "catalog_reader.h"
#include "controls_launch.h"
sd_boot_session probe_boot;
sd_boot_ticket probe_ticket;
sd_catalog probe_catalog;
sd_catalog_mount probe_mount;
sd_catalog_page probe_page;
sd_catalog_page_cache probe_cache;
sd_catalog_release probe_release;
sd_controls_launch probe_controls;
unsigned char probe_control_buffer[16384];
''')
    commands=[];objects=[]
    for name in SOURCES+['src/companion/resource_probe.c']:
        obj=build/(Path(name).stem+'.o');command=[str(LLVM/'clang'),'--target=riscv32','-march=rv32imc','-mno-relax','-Wall','-Werror']
        if name.endswith('.c'):command+=['-std=c99','-Os','-fno-inline']
        if '/companion/' in name:command+=['-ffreestanding','-fno-builtin']
        command+=['-c',str(candidate/name),'-o',str(obj)];commands.append(command);subprocess.run(command,check=True);objects.append(obj)
    lld=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld';elf=build/'firmware.elf'
    command=[str(lld),'--no-relax','-T',str(linker),*[str(p) for p in objects],'-o',str(elf),'-Map='+str(build/'firmware.map')]
    commands.append(command);subprocess.run(command,check=True);check_reset_vector(elf,str(LLVM/'llvm-nm'))
    # Actual 32KiB linker must reject a deliberately oversized global allocation.
    guard_source=build/'stack_overlap.S';guard_source.write_text('.section .bss\n.space 32768\n')
    subprocess.run([str(LLVM/'clang'),'--target=riscv32','-march=rv32imc','-c',str(guard_source),'-o',str(build/'stack_overlap.o')],check=True)
    guard=subprocess.run([str(lld),'--no-relax','-T',str(linker),*[str(p) for p in objects],str(build/'stack_overlap.o'),'-o',str(build/'rejected.elf')],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if not guard.returncode or 'RAM globals must leave at least 1KiB stack' not in guard.stderr:raise RuntimeError('32KiB capacity guard failed')
    undefined=subprocess.check_output([str(LLVM/'llvm-nm'),'-u',str(elf)],text=True)
    if undefined.strip():raise RuntimeError('Unresolved symbols')
    symbols={}
    for line in subprocess.check_output([str(LLVM/'llvm-nm'),'--defined-only',str(elf)],text=True).splitlines():
        f=line.split()
        if len(f)==3:symbols[f[2]]=int(f[0],16)
    command=[str(LLVM/'llvm-objcopy'),'--keep-section=.text','--keep-section=.data','-O','binary',str(elf),str(build/'firmware.bin')]
    commands.append(command);subprocess.run(command,check=True)
    initializer=candidate/'src/firmware/firmware.hex';write_hex(build/'firmware.bin',initializer,32768)
    if len(initializer.read_text().split())!=8192:raise RuntimeError('Incomplete ROM initialization')
    tests=[]
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-memory32k-test-') as d:
        for name,data,bss,interrupt in [('upper-rom-data',257,31,1),('upper-bss',5,26808,1)]:
            result=run(Path(d),name,data,bss,interrupt,(candidate/'src/firmware/start.S').read_text(),32768,True)
            if result['returnCode'] or 'PASS actual PicoRV32 CRT' not in result['output']:raise RuntimeError(str(result))
            tests.append(result);print(result['output'],flush=True)
        negative=run(Path(d),'truncated-ram-address',5,26808,0,(candidate/'src/firmware/start.S').read_text(),32768,True,12,13)
        if not negative['returnCode'] or 'C runtime storage check failed' not in negative['output']:raise RuntimeError('RAM address alias not detected: '+str(negative))
    manifest={'builtAtUTC':datetime.now(timezone.utc).isoformat(),'commands':commands,'resetVector':0,
              'binaryBytes':(build/'firmware.bin').stat().st_size,'romBytes':32768,'ramBytes':32768,
              'padding':'zero-filled complete 32KiB ROM','firmwareHexSHA256':sha(initializer),
              'sourceSHA256':{n:sha(candidate/n) for n in SOURCES+['src/companion/resource_probe.c','src/firmware/system.ld']},
              'qualification':'Resource experiment; all code retained, illustrative state allocated; native main unchanged, companion modules not called'}
    (candidate/'build/firmware/build-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    identity={name:sha(candidate/name) for name in before};identity['src/companion/resource_probe.c']=sha(allocation)
    record={'upstreamCommit':base['upstreamCommit'],'branch':base['branch'],'sourceSHA256':identity,'firmware':manifest,
            'baseSourceSHA256':before,'candidateChanges':['Supervisor ROM and four RAM banks aw12 to aw13','Linker ROM/RAM 32KiB','Combined module code plus illustrative typed state/control buffer','Full 32KiB ROM initializer']}
    (candidate/'build/quartus-input-manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    for name,digest in before.items():
        if sha(ROOT/name)!=digest:raise RuntimeError('Production input changed: '+name)
    archive=ROOT/'build'/(args.label+'-input.tar.gz')
    with tarfile.open(archive,'w:gz') as tf:
        for name in [*identity,'build/quartus-input-manifest.json']:tf.add(candidate/name,arcname=name,recursive=False)
    report={'candidate':str(candidate),'sourceCommit':base['upstreamCommit'],'archiveSHA256':sha(archive),
            'testSourceSHA256':{n:sha(ROOT/n) for n in ['tools/prepare_memory_candidate.py','tools/test_firmware_startup.py','tests/tb_firmware_startup.sv']},'candidateSourceSHA256':identity,'productionInputsUnchanged':True,'firmware':manifest,
            'staticRAMBytes':symbols['_bss_end']-0x10000000,'ramBeforeStackBytes':symbols['__stacktop']-symbols['_bss_end'],
            'symbols':{k:v for k,v in symbols.items() if k.startswith('probe_') or k in ('_start','_bss_end','__stacktop','__stack_limit')},
            'tests':tests,'negativeControl':negative,'capacityGuard':guard.stderr,'limits':['Illustrative allocation, no companion call-path integration','Minimum 1KiB linker stack guard is not whole-program high-water','Map-only planned; no fitted timing or Pocket qualification']}
    dest=ROOT/'research/companion'/args.label;dest.mkdir(parents=True,exist_ok=True)
    (dest/'preparation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'candidate':str(candidate),'archive':str(archive),'binaryBytes':manifest['binaryBytes'],'staticRAMBytes':report['staticRAMBytes'],'inputCount':len(identity)},indent=2))
if __name__=='__main__':main()
