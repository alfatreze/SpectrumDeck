#!/usr/bin/env python3
"""Catalog glyph snapshot/Latin1 renderer with independent full-frame oracle."""
import argparse,hashlib,json,subprocess,shutil
from pathlib import Path
from PIL import Image
from font_atlas import decode
ROOT=Path(__file__).resolve().parents[1]
PAGES=[[],['Café 00000','Jalapeño','Über the border','Cœur and stars ★','ABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789 clipped'],['Piñata retry']]
def full_font(atlas):
 rows=bytearray(3072)
 for cp in range(256):
  bitmap,advance,bx,by=atlas['glyphs'][cp if 32<=cp<=126 or cp>=160 else 32]
  if advance!=6:raise ValueError('Font advance drift')
  for gy in range(bitmap.height):
   for gx in range(bitmap.width):
    if bitmap.getpixel((gx,gy)):
     x,y=bx+gx,atlas['ascent']+by+gy
     if not(0<=x<6 and 0<=y<12):raise ValueError(f'Glyph clip {cp}')
     rows[cp*12+y]|=1<<x
 return rows
def catalog_frame(atlas,state,error,ticket,count,selection,titles):
 image=Image.new('RGB',(320,240),'#101820')
 states=['IDLE','LOADING CATALOG','READING PAGE','READY','DRAINING TRANSFER','ERROR - RETRY AVAILABLE','CANCELED']
 lines={0:'SPECTRUMDECK DIAGNOSTIC',2:states[state],
  10:f'ERROR {error:02X} BYTES {count:04X}',11:f'TICKET {ticket:08X}',12:'A: LOAD / RETRY',13:'B: CANCEL'}
 for row,title in enumerate(titles):
  cells=''.join(ch if 32<=ord(ch)<=126 or 160<=ord(ch)<=255 else '?' for ch in title)
  if len(cells)>38:cells=cells[:37]+'~'
  lines[row+4]=cells
  if row==selection:
   for y in range(16+(row+4)*16,32+(row+4)*16):
    for x in range(8,312):image.putpixel((x,y),(37,67,91))
 for line,text in lines.items():
  for column,ch in enumerate(text):
   bitmap,_,bx,by=atlas['glyphs'][ord(ch)]
   for gy in range(bitmap.height):
    for gx in range(bitmap.width):
     if bitmap.getpixel((gx,gy)):image.putpixel((8+column*8+bx+gx,16+line*16+2+atlas['ascent']+by+gy),(230,237,243))
 return image
def oracle(atlas,index):
 return catalog_frame(atlas,[0,3,3][index],0,[0,0x12345678,0x89abcdef][index],[0,65,256][index],[0,1,0][index],PAGES[index])
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--frame-negative',action='store_true');args=parser.parse_args()
 out=ROOT/'build'/('companion-catalog-display-negative' if args.frame_negative else 'companion-catalog-display-test');out.mkdir(parents=True,exist_ok=True)
 names=['src/fpga/core/companion_catalog_display.sv','src/fpga/core/companion_catalog_bus.sv','src/fpga/core/companion_diagnostic_raster.sv',
  'src/fpga/core/cdc_mailbox.sv','tests/tb_companion_catalog_display.sv','tests/tb_companion_catalog_bus.sv',
  'src/companion/diagnostic_titles.c','src/companion/diagnostic_titles.h','tests/catalog_title_fixture.c',
  'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin','assets/fonts/spectrumdeck-v1/Tamzen-LICENSE.txt',
  'tools/test_companion_catalog_display.py','tools/font_atlas.py','src/companion/catalog_reader.h']
 run=subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-Isrc/companion',names[6],names[8],'-o',str(out/'title-probe')],cwd=ROOT,capture_output=True,text=True)
 (out/'c-compile.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise SystemExit(run.stdout+run.stderr)
 run=subprocess.run([str(out/'title-probe')],capture_output=True)
 (out/'c-run.log').write_bytes(run.stderr)
 if run.returncode or len(run.stdout)!=380:raise SystemExit(run.stderr)
 (out/'titles.bin').write_bytes(run.stdout);(out/'titles.hex').write_text(''.join(f'{v:02x}\n' for v in run.stdout))
 atlas=decode((ROOT/names[9]).read_bytes());(out/'font.hex').write_text(''.join(f'{v:02x}\n' for v in full_font(atlas)))
 shutil.copyfile(ROOT/names[10],out/'Tamzen-LICENSE.txt')
 text=(ROOT/names[0]).read_text()
 if args.frame_negative:text=text.replace('.dst_ready(frame_start)',".dst_ready(1'b1)").replace('status_valid && frame_start','status_valid')
 generated=out/'display-at-run.sv';generated.write_text(text)
 results=[]
 for top,fixture_name,sources in [('tb_companion_catalog_bus',names[5],[ROOT/names[1]]),
  ('tb_companion_catalog_display',names[4],[generated,ROOT/names[2],ROOT/names[3]])]:
  fixture=out/(top+'-at-run.sv');fixture.write_bytes((ROOT/fixture_name).read_bytes())
  run=subprocess.run(['iverilog','-g2012','-s',top,'-o',str(out/(top+'.vvp')),*map(str,sources),str(fixture)],cwd=ROOT,capture_output=True,text=True)
  (out/(top+'-compile.log')).write_text(run.stdout+run.stderr)
  if run.returncode:raise SystemExit(run.stdout+run.stderr)
  run=subprocess.run(['vvp',str(out/(top+'.vvp'))],cwd=out,capture_output=True,text=True,timeout=60)
  (out/(top+'-run.log')).write_text(run.stdout+run.stderr);results.append(run.stdout.strip())
  if args.frame_negative and top=='tb_companion_catalog_display':
   if not run.returncode or 'title snapshot tore within frame' not in run.stdout:raise SystemExit('Frame negative missed: '+run.stdout+run.stderr)
  elif run.returncode or 'PASS catalog' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 if not args.frame_negative:
  pixels=(out/'pixels.hex').read_text().splitlines()
  if len(pixels)!=230400:raise ValueError('Active pixel count')
  for index in range(3):
   image=Image.new('RGB',(320,240));image.putdata([tuple(bytes.fromhex(p)) for p in pixels[index*76800:(index+1)*76800]])
   image.save(out/f'frame-{index}.png');expected=oracle(atlas,index)
   if image.tobytes()!=expected.tobytes():expected.save(out/f'expected-{index}.png');raise ValueError(f'Catalog pixel oracle {index}')
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 evidence={'state':'expected-counterexample' if args.frame_negative else 'passed','results':results,'sourceSHA256':{n:sha(ROOT/n) for n in names},
  'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.sv','.hex','.bin','.png']},
  'tools':{n:sha(Path(shutil.which(n))) for n in ['clang','iverilog','vvp']},
  'qualification':'Host sanitized actual title codec -> generated 190byte pages -> 1616bit mailbox/frame snapshot/registered full3072byte Tamzen font/selection, three complete pixel oracles and separate ABI2 register guards. No actual Pico/APF/title bus composition, native scheduling/cost, Quartus resource/inference/physical CDC/PLL/timing/packing or Pocket proof. This explicit register bundle needs map/resource/physical review; old ABI1/status inputs unchanged.'}
 (ROOT/'research/companion/diagnostic-target'/('catalog-display-negative-results.json' if args.frame_negative else 'catalog-display-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print('\n'.join(results))
if __name__=='__main__':main()
