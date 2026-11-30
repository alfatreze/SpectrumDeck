#!/usr/bin/env python3
"""Verify full-page timing evidence, frame oracles and simulator comparison."""
import hashlib,json,re,subprocess,shutil
from pathlib import Path
from PIL import Image
import catalog
from font_atlas import decode
from test_companion_catalog_display import catalog_frame
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def metrics(text):
 m=re.search(r'frames, commands=(\d+) cycles=(\d+) stack=(\d+) maxstep=(\d+)',text)
 assert m,text[-1000:]
 return list(map(int,m.groups()))
def main():
 out=ROOT/'build/diagnostic-fullpage-budget';phase=ROOT/'build/diagnostic-fullpage-budget-phase-trace';ep=ROOT/'research/companion/diagnostic-target/fullpage-budget-phase-results.json';record=json.loads(ep.read_text())
 for n,h in record['sourceSHA256'].items():assert sha(ROOT/n)==h,n
 for n,h in record['generatedSHA256'].items():assert sha(phase/n)==h,n
 original=(out/'run.log').read_text();compiled=(out/'verilator-run.log').read_text();tagged=(phase/'run.log').read_text()
 assert 'PASS linked C/input/Pico/APF/display' not in original and 'FATAL' not in original
 progress=re.findall(r'Loop progress cycles=(\d+) host=(\d+)',original);assert progress
 assert metrics(compiled)[0]==211 and metrics(compiled)[3]==139064
 assert record['maximumStepEntryState']==2 and record['maximumStepExitState']==3
 assert record['titleFunctionResidenceCyclesInMaximumStep']>0
 atlas=decode((ROOT/'assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin').read_bytes())
 for raw,pixel_name in [(out,'verilator-pixels.hex'),(phase,'pixels.hex')]:
  data=catalog.decode_catalog((raw/'catalog.bin').read_bytes());titles=[g['title'] for g in data['games']]
  pixels=(raw/pixel_name).read_text().splitlines();assert len(pixels)==153600
  for i,state in enumerate([6,3]):
   actual=Image.new('RGB',(320,240));actual.putdata([tuple(bytes.fromhex(v)) for v in pixels[i*76800:(i+1)*76800]])
   expected=catalog_frame(atlas,state,6 if state==6 else 0,0,0,0,titles if state==3 else [])
   assert actual.tobytes()==expected.tobytes(),(raw,pixel_name,state)
 tools={}
 for label,path in [('clang',Path('/opt/homebrew/opt/llvm/bin/clang').resolve()),('lld',ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld'),('verilator',Path(shutil.which('verilator')).resolve()),('vvp',Path(shutil.which('vvp')).resolve())]:
  r=subprocess.run([str(path),'--version' if label!='vvp' else '-V'],capture_output=True,text=True)
  tools[label]={'path':str(path),'SHA256':sha(path),'version':(r.stdout+r.stderr).splitlines()[0]}
 files=[out/'tool-at-run.py',out/'run.log',out/'verilator-build.log',out/'verilator-stage-build.log',out/'verilator-run.log',ROOT/'build/diagnostic-fullpage-budget-compiled/tool-at-run.py',ROOT/'build/diagnostic-fullpage-budget-compiled/compile.log']
 result={'state':'verified-compiled-fullpage-budget-counterexample-Icarus-incomplete','originalCompiledProfileMeasurements':dict(zip(['commands','cycles','observedStackBytes','maximumWholeStepCycles'],metrics(compiled))), 'IcarusPartialReference':{'state':'1200second-wall-timeout-not-completed','lastProgressCycles':int(progress[-1][0]),'lastHostCommands':int(progress[-1][1])},'phaseTraceMeasurements':record['measurements'],'maximumStepEntryExit':['PAGING','READY'],'titleFunctionResidenceCyclesInMaximumStep':record['titleFunctionResidenceCyclesInMaximumStep'],'millisecondsOnlyAtActual7MHz':record['measurements']['maximumWholeStepCycles']/7000,'tools':tools,'phaseEvidenceSHA256':sha(ep),'rawSHA256':{str(p.relative_to(ROOT)):sha(p) for p in files},'reviewToolSHA256':sha(Path(__file__)),'limits':'Compiled profile only; Icarus reference hit1200second wall limit before completion. No cross-simulator equivalence or physical frequency proof. Original full-page tool-at-run preserved; its source digest in late-written driver evidence must not substitute for the saved runner. No frozen firmware change or deadline closure.'}
 (ROOT/'research/companion/diagnostic-target/fullpage-budget-review.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['state','originalCompiledProfileMeasurements','IcarusPartialReference','maximumStepEntryExit','titleFunctionResidenceCyclesInMaximumStep','millisecondsOnlyAtActual7MHz']},indent=2))
if __name__=='__main__':main()
