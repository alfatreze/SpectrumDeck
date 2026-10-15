#!/usr/bin/env python3
"""Fresh actual-entrypoint replay using V11 frozen RTL and a14MHz ideal model."""
import hashlib,json,re,shutil,subprocess,tempfile
from pathlib import Path
from test_catalog_reader import synthetic
from font_atlas import decode
from test_companion_catalog_display import catalog_frame
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target';ep=evidence/'diagnostic-firmware-14mhz-build-results.json';firmware=json.loads(ep.read_text());fw=ROOT/'build/diagnostic-firmware-14mhz'
 for n,h in firmware['sourceSHA256'].items():assert sha(ROOT/n)==h,n
 for n,h in firmware['generatedSHA256'].items():assert sha(fw/n)==h,n
 export=json.loads((evidence/'project-export-v11-results.json').read_text());base=ROOT/'build/diagnostic-export-v11'
 for n,h in export['exportSHA256'].items():assert sha(base/n)==h,n
 old=json.loads((evidence/'diagnostic-entrypoint-results.json').read_text())
 out=ROOT/'build/diagnostic-14mhz-entrypoint';out.mkdir(exist_ok=False)
 for n in ('firmware.hex','font.hex','firmware.bin'):shutil.copyfile(fw/n,out/n)
 symbols={s.split()[-1]:int(s.split()[0],16) for s in (fw/'symbols.txt').read_text().splitlines() if len(s.split())==3}
 text=(ROOT/'tests/tb_companion_diagnostic_entrypoint.sv').read_text().replace('PLACEHOLDER_STEP',f"{symbols['sd_diagnostic_metadata_catalog_loop_step']:08x}").replace('PLACEHOLDER_BSS',f"{symbols['_bss_end']:08x}")
 for a,b in [('always #71 supervisor_clk=~supervisor_clk;','always #35.714 supervisor_clk=pll_reset ? 0 : ~supervisor_clk;'),('always #41 pixel_clk=~pixel_clk;','always #41 pixel_clk=pll_reset ? 0 : ~pixel_clk;'),('forever #41 pixel_clk_90=~pixel_clk_90;','forever #41 pixel_clk_90=pll_reset ? 0 : ~pixel_clk_90;'),('initial begin #1500;supervisor_locked=1;pixel_locked=1;end','always @(posedge clk_74a)begin supervisor_locked<=!pll_reset;pixel_locked<=!pll_reset;end')]:
  assert text.count(a)==1,a;text=text.replace(a,b)
 fixture=out/'fixture-at-run.sv';fixture.write_text(text)
 body=out/'companion_diagnostic_core_body.svh';text=(base/'project/diagnostic'/body.name).read_text();assert text.count('.CLOCK_HZ(7000000)')==1;body.write_text(text.replace('.CLOCK_HZ(7000000)','.CLOCK_HZ(14000000)'))
 data=synthetic(1);assert len(data)==247;(out/'catalog.bin').write_bytes(data);(out/'catalog.hex').write_text(''.join(f'{b:02x}\n' for b in data))
 names=[n for n in old['sourceSHA256'] if (n.startswith('src/fpga/core/') and n.endswith(('.sv','.v'))) or (n.startswith('src/fpga/diagnostic/') and n.endswith('.sv')) or n=='src/fpga/apf/common.v']
 rtl=[]
 for n in names:
  if n in ['src/fpga/core/core_bridge_cmd.v','src/fpga/diagnostic/companion_diagnostic_clocks.sv']:continue
  p=base/'project'/Path(n).relative_to('src/fpga');assert p.is_file(),p;rtl.append(p)
 rtl += [base/'project/diagnostic/companion_diagnostic_startup.sv',base/'project/diagnostic/companion_top_bridge_cmd.v'];rtl=list(dict.fromkeys(rtl))
 stage=Path(tempfile.mkdtemp(prefix='spectrumdeck-entrypoint-14mhz-'))
 files=[fixture,body,*rtl];assert len({p.name for p in files})==len(files)
 for p in files:shutil.copyfile(p,stage/p.name)
 for n in ('firmware.hex','font.hex','catalog.hex'):shutil.copyfile(out/n,stage/n)
 command=['verilator','--binary','--timing','-j','4','-Wno-fatal','--top-module','tb_companion_diagnostic_entrypoint','--Mdir','obj',fixture.name,*[p.name for p in rtl]]
 (out/'command.json').write_text(json.dumps({'stage':str(stage),'command':command},indent=2)+'\n')
 with (out/'compile.log').open('w') as log:r=subprocess.run(command,cwd=stage,stdout=log,stderr=subprocess.STDOUT,timeout=180)
 assert not r.returncode,(out/'compile.log').read_text()
 with (out/'run.log').open('w') as log:r=subprocess.run([str(stage/'obj/Vtb_companion_diagnostic_entrypoint')],cwd=stage,stdout=log,stderr=subprocess.STDOUT,timeout=180)
 result=(out/'run.log').read_text();assert not r.returncode and 'PASS marker-free diagnostic entrypoint/core' in result,result
 for n in ('pixels.hex','frame-status.hex'):shutil.copyfile(stage/n,out/n)
 pixels=(out/'pixels.hex').read_text().splitlines();statuses=[int(v,16) for v in (out/'frame-status.hex').read_text().splitlines()];assert len(pixels)==230400 and len(statuses)==3
 atlas=decode((ROOT/'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin').read_bytes())
 for i,status in enumerate(statuses):
  state=status&255;actual=Image.new('RGB',(320,240));actual.putdata([tuple(bytes.fromhex(v)) for v in pixels[i*76800:(i+1)*76800]])
  expected=catalog_frame(atlas,state,(status>>8)&255,(status>>16)&0xffffffff,(status>>48)&65535,(status>>72)&255,['Café 00000'] if state==3 else [])
  actual.save(out/f'frame-{i}.png');assert actual.tobytes()==expected.tobytes(),'Frame oracle'
 m=re.search(r'commands=(\d+) cycles=(\d+) stack=(\d+) maxstep=(\d+)',result);assert m
 record={'state':'passed-14MHz-marker-free-entrypoint','measurements':dict(zip(['commands','cycles','observedStackBytes','maximumObservedLoopCycles'],map(int,m.groups()))),'result':result,'firmwareBuildEvidenceSHA256':sha(ep),'frozenV11ExportEvidenceSHA256':sha(evidence/'project-export-v11-results.json'),'RTL_SHA256':{str(p.relative_to(base)):sha(p) for p in rtl},'toolSHA256':sha(Path(__file__)),'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'limits':'Compiled two-state model with reset-aware ideal14MHz PLL output; no vendor PLL startup/frequency/phase/physical CDC/I/O/timing/device guarantee. Actual newly linked entrypoint on preserved V11 diagnostic body with only timebase14M; finite247Bcatalog/emulatedhost/PAD.'}
 (evidence/'diagnostic-14mhz-entrypoint-results.json').write_text(json.dumps(record,indent=2)+'\n');print(result)
if __name__=='__main__':main()
