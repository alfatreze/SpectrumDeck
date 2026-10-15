#!/usr/bin/env python3
"""Link a configured companion-only firmware, initializer and APF top binding."""
import argparse,hashlib,json,re,subprocess,shutil
from pathlib import Path
from build_firmware import check_reset_vector,write_hex
from font_atlas import decode
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def configuration(path):
 c=json.loads(path.read_text());assert c['kind']=='isolated-diagnostic-profile'
 assert 0<=c['slot']<=65535 and 0<c['timeout_ms']<=0x7fffffff and 0<c['parser_read_budget']<=256
 windows=[c[k] for k in ['transport_window','catalog_window','metadata_window']]
 assert len(set(windows))==3
 assert all(0<=w<=0xffffff and (w>>6) not in [0,0x4000] for w in windows)
 assert 0<c['buffer_base']<=0xffffff00 and c['buffer_base']%4==0 and c['buffer_base']>>24!=0xf8
 assert c['clock_hz']==14000000 and c['pixel_hz']==12288000
 return c

def main():
 p=argparse.ArgumentParser();p.add_argument('--config',type=Path,default=ROOT/'configs/diagnostic-target-14mhz.json');p.add_argument('--out',type=Path,default=ROOT/'build/diagnostic-firmware-14mhz');args=p.parse_args()
 out=args.out.resolve();out.mkdir(parents=True,exist_ok=True);c=configuration(args.config)
 defs={'SLOT':c['slot'],'TRANSPORT_BASE':c['transport_window']<<8,'CATALOG_BASE':c['catalog_window']<<8,'METADATA_BASE':c['metadata_window']<<8,'TIMEOUT_MS':c['timeout_ms'],'READ_BUDGET':c['parser_read_budget']}
 (out/'diagnostic_config.h').write_text('/* Generated explicit diagnostic-only configuration. */\n'+''.join(f'#define SD_CONFIG_{n} 0x{v:x}u\n' for n,v in defs.items()))
 libraries=['diagnostic_transport','catalog_transport','catalog_reader','diagnostic_application','diagnostic_input','diagnostic_presentation','diagnostic_titles','diagnostic_catalog_loop','diagnostic_metadata','diagnostic_metadata_recovery','diagnostic_metadata_catalog_loop']
 sources=['src/firmware/start.S','src/diagnostic/main.c','src/diagnostic/runtime.c']+[f'src/companion/{n}.c' for n in libraries]
 llvm=Path('/opt/homebrew/opt/llvm/bin');lld=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld';objects=[]
 commands=[]
 for source in sources:
  obj=out/(Path(source).stem+'.o');objects.append(str(obj))
  command=[str(llvm/'clang'),'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-mno-relax','-ffreestanding','-fno-builtin','-ffunction-sections','-fdata-sections','-Os','-g','-fstack-usage','-Wall','-Wextra','-Werror','-Isrc/companion','-I'+str(out),'-c',source,'-o',str(obj)]
  commands.append(command);run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
  (out/(obj.stem+'-compile.log')).write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 command=[str(lld),'--no-relax','--gc-sections','-T','src/firmware/system.ld',*objects,'-Map='+str(out/'firmware.map'),'-o',str(out/'firmware.elf')];commands.append(command)
 run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True);(out/'link.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 check_reset_vector(out/'firmware.elf',str(llvm/'llvm-nm'))
 symbols=subprocess.check_output([str(llvm/'llvm-nm'),'-n',str(out/'firmware.elf')],text=True);(out/'symbols.txt').write_text(symbols)
 table={s.split()[-1]:int(s.split()[0],16) for s in symbols.splitlines() if len(s.split())==3}
 subprocess.run([str(llvm/'llvm-objcopy'),'--output-target=binary',str(out/'firmware.elf'),str(out/'firmware.bin')],check=True);write_hex(out/'firmware.bin',out/'firmware.hex',capacity=16384)
 disassembly=subprocess.check_output([str(llvm/'llvm-objdump'),'-d',str(out/'firmware.elf')],text=True);(out/'disassembly.txt').write_text(disassembly)
 atlas=decode((ROOT/'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin').read_bytes());font=bytearray(3072)
 for cp in range(256):
  bitmap,advance,bx,by=atlas['glyphs'][cp if 32<=cp<=126 or cp>=160 else 32];assert advance==6
  for gy in range(bitmap.height):
   for gx in range(bitmap.width):
    if bitmap.getpixel((gx,gy)):
     x,y=bx+gx,atlas['ascent']+by+gy;assert 0<=x<6 and 0<=y<12;font[cp*12+y]|=1<<x
 (out/'font.hex').write_text(''.join(f'{v:02x}\n' for v in font));shutil.copyfile(ROOT/'assets/fonts/spectrumdeck-v1/Tamzen-LICENSE.txt',out/'Tamzen-LICENSE.txt')
 # Configured physical top has the identical APF physical interface.
 original=(ROOT/'src/fpga/diagnostic/companion_diagnostic_apf_top.v').read_text()
 start=original.index('module companion_diagnostic_apf_top #(');end=original.index(')(',start)+2
 header=original[start:end];replacement='module spectrumdeck_diagnostic_configured_top ('
 text=original.replace(header,replacement,1)
 anchor='companion_diagnostic_core_top #(.SLOT_CONFIGURED(SLOT_CONFIGURED),.CATALOG_SLOT(CATALOG_SLOT),\n .TRANSPORT_WINDOW(TRANSPORT_WINDOW),.CATALOG_WINDOW(CATALOG_WINDOW),.METADATA_WINDOW(METADATA_WINDOW),\n .BUFFER_BASE(BUFFER_BASE),.ROM_FILE(ROM_FILE),.FONT_FILE(FONT_FILE)) ic ('
 binding=f'''companion_diagnostic_core_top #(.SLOT_CONFIGURED(1),.CATALOG_SLOT(16'h{c['slot']:04x}),
 .TRANSPORT_WINDOW(24'h{c['transport_window']:06x}),.CATALOG_WINDOW(24'h{c['catalog_window']:06x}),.METADATA_WINDOW(24'h{c['metadata_window']:06x}),
 .BUFFER_BASE(32'h{c['buffer_base']:08x}),.ROM_FILE("diagnostic/firmware.hex"),.FONT_FILE("diagnostic/font.hex")) ic ('''
 assert text.count(anchor)==1;text=text.replace(anchor,binding)
 assert text.replace(binding,anchor).replace(replacement,header)==original
 (out/'configured_top.v').write_text(text)
 paths=sources+[f'src/companion/{n}.h' for n in libraries]+['src/firmware/system.ld','src/companion/diagnostic_transport_registers.h','src/companion/diagnostic_catalog_registers.h','src/companion/diagnostic_presentation_registers.h','src/companion/diagnostic_loop.h','src/fpga/diagnostic/companion_diagnostic_apf_top.v','assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin','assets/fonts/spectrumdeck-v1/Tamzen-LICENSE.txt','tools/build_diagnostic_14mhz_firmware.py','tools/build_firmware.py','tools/font_atlas.py','tools/catalog.py']
 tools=[llvm/'clang',lld,llvm/'llvm-nm',llvm/'llvm-objcopy',llvm/'llvm-objdump']
 record={'state':'linked-configured-diagnostic-not-device-qualified','configuration':c,'configurationSHA256':sha(args.config),'sourceSHA256':{n:sha(ROOT/n) for n in paths},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.h','.v','.elf','.bin','.hex','.map','.txt','.log','.su']},'toolsSHA256':{str(p):sha(p) for p in tools},'LLVMVersion':subprocess.check_output([str(llvm/'clang'),'--version'],text=True),'commands':commands,'romBytes':(out/'firmware.bin').stat().st_size,'globalBytes':table['_bss_end']-table['_data_start'],'stackFrames':{p.name:p.read_text() for p in out.glob('*.su')},'limits':'Actual RV32I link/resetvector/global-stack assertions and initializer/configured-top generation. No native execution of this entrypoint, fulltop/physical/deadline/card/packaging/timing/CDC qualification yet. Marker-free source; generated files need exporter placing initializers under diagnostic/.'}
 (ROOT/'research/companion/diagnostic-target/diagnostic-firmware-14mhz-build-results.json').write_text(json.dumps(record,indent=2)+'\n');print('Linked marker-free diagnostic: ROM',record['romBytes'],'globals',record['globalBytes'],'explicit configuration, no hardware build')
if __name__=='__main__':main()
