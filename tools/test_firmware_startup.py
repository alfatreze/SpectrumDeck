#!/usr/bin/env python3
"""Actual startup/PicoRV32/synchronous ROM/byte-bank RAM poisoned-reset proof."""
import hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
from build_firmware import check_reset_vector,write_hex
ROOT=Path(__file__).resolve().parents[1]
LLVM=Path('/opt/homebrew/opt/llvm/bin');LLD=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld'
SOURCES=['src/firmware/start.S','src/firmware/system.ld','src/fpga/core/picovr32/picorv32.v','src/fpga/core/sprom.v','src/fpga/core/spram.v','tests/tb_firmware_startup.sv','tools/test_firmware_startup.py']

def fixture(data,bss):
    values=[(i*37+11)&255 for i in range(data)]
    text='''/* SPDX-License-Identifier: MIT */
.section .text
.globl main
main:
 la t0, __stacktop
 bne sp, t0, fail
 addi sp, sp, -32
 sw ra, 0(sp)
 la t0, _data_start
 la t1, _data_end
 la t2, expected
1:
 bgeu t0, t1, 2f
 lbu t3, 0(t0)
 lbu t4, 0(t2)
 bne t3, t4, fail
 addi t0, t0, 1
 addi t2, t2, 1
 j 1b
2:
 la t0, _bss_start
 la t1, _bss_end
3:
 bgeu t0, t1, 4f
 lbu t3, 0(t0)
 bnez t3, fail
 addi t0, t0, 1
 j 3b
4:
 li t0, 0x30000000
 li t1, 0x600d600d
 sw t1, 0(t0)
 j 4b
fail:
 li t0, 0x30000000
 li t1, 0xbad00bad
 sw t1, 0(t0)
 j fail
.section .rodata
expected:
'''
    text+='.byte '+','.join(map(str,values or [0]))+'\n'
    if values:text+='\n.section .data\n.byte '+','.join(map(str,values))+'\n'
    if bss:text+='\n.section .bss\n.space '+str(bss)+'\n'
    return text

def run(temp,name,data,bss,interrupt,startup,capacity=16384,high_rom=False,aw=None,rom_aw=None):
    work=temp/name;work.mkdir();(work/'main.S').write_text(fixture(data,bss).replace('.globl main', '.space 16400\n.globl main', 1) if high_rom else fixture(data,bss));(work/'start.S').write_text(startup)
    for n in ('picorv32.v','sprom.v','spram.v'):shutil.copyfile(ROOT/'src/fpga/core'/('picovr32/'+n if n=='picorv32.v' else n),work/n)
    shutil.copyfile(ROOT/'tests/tb_firmware_startup.sv',work/'tb.sv')
    for src in ('main','start'):
        subprocess.run([str(LLVM/'clang'),'--target=riscv32','-march=rv32imc','-mno-relax','-c',str(work/(src+'.S')),'-o',str(work/(src+'.o'))],check=True)
    linker=work/'system.ld'
    linker.write_text((ROOT/'src/firmware/system.ld').read_text().replace('LENGTH = 16K', 'LENGTH = '+str(capacity)))
    elf=work/'startup.elf'
    subprocess.run([str(LLD),'--no-relax','-T',str(linker),str(work/'main.o'),str(work/'start.o'),'-o',str(elf)],check=True)
    check_reset_vector(elf,str(LLVM/'llvm-nm'))
    symbols={}
    for line in subprocess.check_output([str(LLVM/'llvm-nm'),'--defined-only',str(elf)],text=True).splitlines():
        f=line.split()
        if len(f)==3:symbols[f[2]]=int(f[0],16)
    subprocess.run([str(LLVM/'llvm-objcopy'),'--keep-section=.text','--keep-section=.data','-O','binary',str(elf),str(work/'startup.bin')],check=True)
    write_hex(work/'startup.bin',work/'startup.hex',capacity)
    parameters=['-G'+k+'='+str(symbols[v]-0x10000000) for k,v in [('DATA_START','_data_start'),('DATA_END','_data_end'),('BSS_START','_bss_start'),('BSS_END','_bss_end')]]
    command=['verilator','--binary','--timing','-j','4','-Wno-fatal','--top-module','tb_firmware_startup','-GINTERRUPT='+str(interrupt),'-GAW='+str(aw if aw is not None else capacity.bit_length()-3),'-GROM_AW='+str(rom_aw if rom_aw is not None else (aw if aw is not None else capacity.bit_length()-3)),'-GMAX_CYCLES='+str(2000000 if capacity>16384 else 500000),*parameters,'tb.sv','picorv32.v','sprom.v','spram.v']
    with (work/'compile.log').open('w') as log:subprocess.run(command,cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True)
    result=subprocess.run([str(work/'obj_dir/Vtb_firmware_startup')],cwd=work,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    return {'case':name,'dataBytes':data,'bssBytes':bss,'interrupt':bool(interrupt),'returnCode':result.returncode,'output':result.stdout.strip(),'symbols':{k:v for k,v in symbols.items() if k in ('_start','_data_start','_data_end','_bss_start','_bss_end','_idata_start','__stacktop')},'fixtureSHA256':hashlib.sha256((work/'main.S').read_bytes()).hexdigest(),'hexSHA256':hashlib.sha256((work/'startup.hex').read_bytes()).hexdigest()}

def main():
    before={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in SOURCES}
    startup=(ROOT/'src/firmware/start.S').read_text()
    # Pin old reset scaffold; do not let a later HEAD turn the negative control positive.
    old=subprocess.check_output(['git','show','4d28062:src/firmware/start.S'],cwd=ROOT,text=True)
    cases=[]
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-crt-') as d:
        temp=Path(d)
        for name,data,bss,interrupt in [('empty',0,0,0),('odd',3,31,0),('interrupted',257,263,1),('bss-interrupted',0,263,1),('native-bss',5,6924,0)]:
            r=run(temp,name,data,bss,interrupt,startup)
            if r['returnCode'] or 'PASS actual PicoRV32 CRT' not in r['output']:raise RuntimeError(json.dumps(r))
            cases.append(r);print(r['output'],flush=True)
        negatives=[]
        for name,data,bss in [('old-data',3,0),('old-bss',0,31)]:
            negative=run(temp,name,data,bss,0,old)
            if negative['returnCode']==0 or 'C runtime storage check failed' not in negative['output']:raise RuntimeError('Old startup not detected: '+str(negative))
            negatives.append(negative)
    # Check the production linker's reserved stack gate with otherwise valid sections.
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-stack-guard-') as d:
        temp=Path(d);probe=temp/'overlap.S';probe.write_text(fixture(0,15361))
        subprocess.run([str(LLVM/'clang'),'--target=riscv32','-march=rv32imc','-mno-relax','-c',str(probe),'-o',str(temp/'main.o')],check=True)
        subprocess.run([str(LLVM/'clang'),'--target=riscv32','-march=rv32imc','-mno-relax','-c',str(ROOT/'src/firmware/start.S'),'-o',str(temp/'start.o')],check=True)
        guard=subprocess.run([str(LLD),'--no-relax','-T',str(ROOT/'src/firmware/system.ld'),str(temp/'main.o'),str(temp/'start.o'),'-o',str(temp/'overlap.elf')],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        if not guard.returncode or 'RAM globals must leave at least 1KiB stack' not in guard.stderr:raise RuntimeError('Stack overlap guard not enforced')
    after={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in SOURCES}
    if before!=after:raise RuntimeError('Inputs changed during startup test')
    report={'reservedStackGuard':guard.stderr.strip(),'inputsUnchanged':True,'cases':cases,'negativeControls':negatives,'sourceSHA256':{s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in SOURCES},'qualification':'Actual startup/CPU/memories and varied acknowledgment cadence; fixture main/APF reset stimulus, not production main or Pocket validation'}
    out=ROOT/'research/companion/firmware-startup';out.mkdir(parents=True,exist_ok=True);(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS old startup rejected by poisoned data/BSS check')
if __name__=='__main__':main()
