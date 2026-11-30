#!/usr/bin/env python3
"""One full native replay of frozen V7 with reset-aware ideal PLL models."""
import argparse,hashlib,json,re,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--version',choices=['v7','v8','v9'],default='v7');args=parser.parse_args()
 evidence=ROOT/'research/companion/diagnostic-target';export_path=evidence/('project-export-'+args.version+'-results.json')
 export=json.loads(export_path.read_text());base=ROOT/('build/diagnostic-export-'+args.version)
 for n,h in export['exportSHA256'].items():assert sha(base/n)==h,n
 native_path=evidence/'diagnostic-entrypoint-results.json';native=json.loads(native_path.read_text());raw=ROOT/'build/diagnostic-entrypoint-test'
 for n,h in native['generatedSHA256'].items():assert sha(raw/n)==h,n
 out=ROOT/('build/diagnostic-bridge-domain-native-test' if args.version=='v9' else 'build/diagnostic-startup-state-native-test' if args.version=='v8' else 'build/diagnostic-startup-native-test');out.mkdir(exist_ok=False)
 for n in ['firmware.hex','font.hex','catalog.hex']:shutil.copyfile(raw/n,out/n)
 shutil.copyfile(base/'project/diagnostic/companion_diagnostic_core_body.svh',out/'companion_diagnostic_core_body.svh')
 text=(raw/'fixture-at-run.sv').read_text()
 for old,new in [('always #71 supervisor_clk=~supervisor_clk;','always #71 supervisor_clk=pll_reset ? 0 : ~supervisor_clk;'),
 ('always #41 pixel_clk=~pixel_clk;','always #41 pixel_clk=pll_reset ? 0 : ~pixel_clk;'),
 ('forever #41 pixel_clk_90=~pixel_clk_90;','forever #41 pixel_clk_90=pll_reset ? 0 : ~pixel_clk_90;'),
 ('initial begin #1500;supervisor_locked=1;pixel_locked=1;end','always @(posedge clk_74a)begin supervisor_locked<=!pll_reset;pixel_locked<=!pll_reset;end')]:
  assert text.count(old)==1,old;text=text.replace(old,new)
 fixture=out/'fixture-at-run.sv';fixture.write_text(text);shutil.copyfile(Path(__file__),out/'tool-at-run.py')
 names=[n for n in native['sourceSHA256'] if (n.startswith('src/fpga/core/') and n.endswith(('.sv','.v'))) or (n.startswith('src/fpga/diagnostic/') and n.endswith('.sv')) or n=='src/fpga/apf/common.v']
 rtl=[]
 for n in names:
  if n in ['src/fpga/core/core_bridge_cmd.v','src/fpga/diagnostic/companion_diagnostic_clocks.sv']:continue
  f=base/'project'/Path(n).relative_to('src/fpga');assert f.is_file(),f;rtl.append(str(f))
 rtl += [str(base/'project/diagnostic/companion_diagnostic_startup.sv'),str(base/'project/diagnostic/companion_top_bridge_cmd.v')]
 r=subprocess.run(['iverilog','-g2012','-I',str(out),'-s','tb_companion_diagnostic_entrypoint','-o',str(out/'test.vvp'),str(fixture),*dict.fromkeys(rtl)],capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr);assert not r.returncode,r.stderr
 with (out/'run.log').open('w') as log:
  r=subprocess.run(['vvp','-i','-n',str(out/'test.vvp')],cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=420)
 result=(out/'run.log').read_text();assert not r.returncode and 'PASS marker-free diagnostic entrypoint/core' in result,result
 for n in ['pixels.hex','frame-status.hex']:assert sha(out/n)==sha(raw/n),n
 m=re.search(r'commands=(\d+) cycles=(\d+) stack=(\d+) maxstep=(\d+)',result);assert m
 record={'state':'passed-frozen-'+args.version+'-native-replay','result':result,'exportEvidenceSHA256':sha(export_path),'baselineEvidenceSHA256':sha(native_path),
 'measurements':dict(zip(['commands','cycles','observedStackBytes','maximumObservedLoopCycles'],map(int,m.groups()))),
 'sourceSHA256':{'tools/test_diagnostic_startup_native.py':sha(Path(__file__))},'generatedSHA256':{f.name:sha(f) for f in out.iterdir() if f.is_file()},
 'limits':'Actual linked firmware/Pico/synchronousROM/poisonedRAM/APF/metadata/title raster on frozen V7, finite247Bcatalog and emulated host/PAD. Ideal reset-aware PLL model, not vendor startup, frequency/phase, physical CDC/I/O/timing/packing/Pocket or worstcase budget proof.'}
 (evidence/('bridge-domain-native-results.json' if args.version=='v9' else 'startup-state-native-results.json' if args.version=='v8' else 'startup-native-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(result)
if __name__=='__main__':main()
