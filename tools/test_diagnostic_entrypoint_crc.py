#!/usr/bin/env python3
"""CRC rejection by actual marker-free diagnostic firmware/core."""
import hashlib,json,re,shutil,subprocess
from pathlib import Path
from prepare_companion_top_bridge import top_bridge
from font_atlas import decode
from test_companion_catalog_display import catalog_frame
from test_catalog_reader import synthetic
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ep=ROOT/'research/companion/diagnostic-target/diagnostic-firmware-build-results.json';build=json.loads(ep.read_text());base=ROOT/'build/diagnostic-firmware'
 for n,h in build['sourceSHA256'].items():assert sha(ROOT/n)==h,n
 for n,h in build['generatedSHA256'].items():assert sha(base/n)==h,n
 assert build['configuration']==json.loads((ROOT/'configs/diagnostic-target.json').read_text())
 out=ROOT/'build/diagnostic-entrypoint-crc-test';out.mkdir(parents=True,exist_ok=True)
 for n in ['firmware.hex','firmware.elf','font.hex','firmware.bin','firmware.map']:shutil.copyfile(base/n,out/n)
 symbols={s.split()[-1]:int(s.split()[0],16) for s in (base/'symbols.txt').read_text().splitlines() if len(s.split())==3}
 text=(ROOT/'tests/tb_companion_diagnostic_entrypoint.sv').read_text().replace('PLACEHOLDER_STEP',f"{symbols['sd_diagnostic_metadata_catalog_loop_step']:08x}").replace('PLACEHOLDER_BSS',f"{symbols['_bss_end']:08x}")
 def replace(a,b):
  nonlocal text
  assert text.count(a)==1,a;text=text.replace(a,b)
 replace('cancel_pixels==76800 && first_pixels==76800 && reload_pixels==76800','cancel_pixels==76800 && first_pixels==76800')
 replace('commands!=41','commands!=3')
 replace('PASS marker-free diagnostic entrypoint/core: canceled late header/drain/neutral-A CRC retry/runtime same-size008A','PASS marker-free diagnostic CRC error/core: canceled late header/drain/neutral-A corruptedCRC rejected/unpublished error')
 replace("(captured_status[7:0]==3 && captured_status[47:16]==21 && !first_pixels)?2:\n     (captured_status[7:0]==3 && captured_status[47:16]==41 && !reload_pixels)?3:0;", "(captured_status[7:0]==5 && captured_status[47:16]==3 && !first_pixels)?2:0;")
 replace("captured_status[15:8]!=0 || (captured_status[95:64]!=1 || captured_status[63:48]!=64)", "captured_status[15:8]!=2 || (captured_status[95:64]!=0 || captured_status[63:48]!=183)")
 replace('  if(dut.pr)begin','  if(dut.pr)begin\n   if(dut.island.display.visible_status[7:0]==3)$fatal(1,"corrupted CRC published READY");')
 replace("  wait(first_pixels==76800);reloaded=1;\n  host_write(32'hf8000020,32'h345);host_write(32'hf8000024,247);host_write(32'hf8000000,32'h434d008a);", '  wait(first_pixels==76800);')
 replace('catalog[offset+n],(n+1<count?', "((offset==64 && n==0)?catalog[offset+n]^8'h01:catalog[offset+n]),(n+1<count?")
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 catalog=synthetic(1);assert len(catalog)==247;(out/'catalog.bin').write_bytes(catalog);(out/'catalog.hex').write_text(''.join(f'{v:02x}\n' for v in catalog))
 body=out/'companion_diagnostic_core_body.svh';body.write_bytes((ROOT/'src/fpga/diagnostic/companion_diagnostic_core_body.svh').read_bytes())
 bridge=out/'bridge-at-run.v';bridge.write_text(top_bridge((ROOT/'src/fpga/core/core_bridge_cmd.v').read_text()))
 old=json.loads((ROOT/'research/companion/diagnostic-target/physical-core-results.json').read_text())
 names=list(dict.fromkeys(list(old['sourceSHA256'])+list(build['sourceSHA256'])+['configs/diagnostic-target.json','tools/test_diagnostic_entrypoint_crc.py','tests/tb_companion_diagnostic_entrypoint.sv','tools/test_catalog_reader.py','tools/catalog.py','tools/test_companion_catalog_display.py','tools/font_atlas.py']))
 rtl=[n for n in names if n.startswith('src/fpga/core/') and n.endswith(('.sv','.v')) and n!='src/fpga/core/core_bridge_cmd.v']
 rtl += [n for n in names if n.startswith('src/fpga/diagnostic/') and n.endswith('.sv') and n!='src/fpga/diagnostic/companion_diagnostic_clocks.sv']
 rtl.append('src/fpga/apf/common.v');rtl=list(dict.fromkeys(rtl))
 run=subprocess.run(['iverilog','-g2012','-I',str(out),'-s','tb_companion_diagnostic_entrypoint','-o',str(out/'test.vvp'),str(fixture),str(bridge),*rtl],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 (out/'tool-at-run.py').write_bytes(Path(__file__).read_bytes())
 with (out/'run.log').open('w') as log:run=subprocess.run(['vvp','-i','-n',str(out/'test.vvp')],cwd=out,stdout=log,stderr=subprocess.STDOUT,text=True,timeout=420)
 result=(out/'run.log').read_text();assert not run.returncode and 'PASS marker-free diagnostic CRC error/core' in result,result
 pixels=(out/'pixels.hex').read_text().splitlines();statuses=[int(v,16) for v in (out/'frame-status.hex').read_text().splitlines()];assert len(pixels)==153600 and len(statuses)==2
 atlas=decode((ROOT/'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin').read_bytes())
 for i,status in enumerate(statuses):
  state=status&255;error=(status>>8)&255;ticket=(status>>16)&0xffffffff;count=(status>>48)&65535;selected=(status>>72)&255
  actual=Image.new('RGB',(320,240));actual.putdata([tuple(bytes.fromhex(v)) for v in pixels[i*76800:(i+1)*76800]])
  expected=catalog_frame(atlas,state,error,ticket,count,selected,['Café 00000'] if state==3 else []);actual.save(out/f'frame-{i}.png');assert actual.tobytes()==expected.tobytes(),'Entrypoint pixel oracle'
 match=re.search(r'commands=(\d+) cycles=(\d+) stack=(\d+) maxstep=(\d+)',result);assert match
 evidence={'state':'passed','result':result,'firmwareBuildEvidenceSHA256':sha(ep),'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.sv','.svh','.v','.elf','.bin','.hex','.map','.png','.log','.py']},'measurements':dict(zip(['commands','cycles','observedStackBytes','maximumObservedLoopCycles'],map(int,match.groups()))),'frameStatus':statuses,'limits':'Host payload-stream corruption with unchanged catalog/header CRC; actual firmware ERROR and no READY/title publication. Actual marker-free linked diagnostic firmware/Pico/CRT/synchronousROM/poisonedRAM/isolated core/real APF commands/broker/metadata/result/copy/drain/title raster. No forced CPU transactions or firmware marker writes. Modeled host/receiver words, ideal PLL clock model/vendor table model, finite247Bcatalog. Not physical APF PHY/DDIO/vendorPLL/CDC/I/O/startup/occupiedclockloss/arbitrarylatewrite/Pocket/worstcasequalification.'}
 (ROOT/'research/companion/diagnostic-target/diagnostic-entrypoint-crc-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print(result)
if __name__=='__main__':main()
