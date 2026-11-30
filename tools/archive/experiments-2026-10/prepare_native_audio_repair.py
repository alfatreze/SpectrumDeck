#!/usr/bin/env python3
"""Export the tested audio delta over frozen A2; strict map only, never fit."""
import hashlib,json,shutil,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';previous=json.loads((ev/'native-fullcore-preparation-a2.json').read_text());base=Path(previous['candidate']);old=previous['sourceSHA256'];assert len(old)==223
 for n,h in old.items():assert sha(base/n)==h,n
 for name,state in [('audio-boundary-results.json','passed-source-composition-not-physical-closure'),('audio-vendor-fifo-results.json','passed-installed-Intel-FIFO-source-composition')]:
  proof=json.loads((ev/name).read_text());assert proof['state']==state
  for n,h in proof['sourceSHA256'].items():assert sha(ROOT/n)==h,('Stale audio proof',n)
 out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-audio-r2-',dir=ROOT/'build'))
 for n in old:
  p=out/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,p)
 changed=[f'src/fpga/core/{n}' for n in ['audio.qip','audio_mixer.sv','sync_fifo.sv','sound_i2s.sv']]
 for n in changed:shutil.copy2(ROOT/n,out/n)
 new='src/fpga/core/audio_control_cdc.sv';shutil.copy2(ROOT/new,out/new)
 p=out/'src/fpga/core/core_top.sv';s=p.read_text();assert s.count('      // .reset()')==1
 s=s.replace('      // .reset()','      .control_clk(clk_pico),\n      .reset(~reset_n),');p.write_text(s)
 # Core top already has normalized LF in this frozen export; no other changes.
 original=(base/'src/fpga/core/core_top.sv').read_text();assert s.replace('      .control_clk(clk_pico),\n      .reset(~reset_n),','      // .reset()')==original
 changed+=['src/fpga/core/core_top.sv']
 # Verify the exact audio instance against the syntax-checked checkout binding.
 import re
 pattern=r'  audio_mixer #\(.*?\n  \);'
 assert re.search(pattern,s,re.S).group()==re.search(pattern,(ROOT/'src/fpga/core/core_top.sv').read_text(),re.S).group()
 after={n:sha(out/n) for n in list(old)+[new]}
 assert {n for n in old if old[n]!=after[n]}==set(changed)
 assert all(after[n]==h for n,h in old.items() if '/apf/' in n or n.endswith(('.sdc','.hex')))
 assert (out/'src/fpga/core/audio.qip').read_text().count('"audio_control_cdc.sv"')==1
 manifest=json.loads((base/'build/quartus-input-manifest.json').read_text());manifest['sourceSHA256']=after;manifest['candidateChanges'].append('Audio-r2 coherent controls/reset/vendor-FIFO read/backpressure repair; strict SDC, no CPU/FDC change')
 (out/'build').mkdir(exist_ok=True);(out/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 archive=out.with_suffix('.tar.gz')
 with tarfile.open(archive,'w:gz') as t:
  for n in after:t.add(out/n,arcname=n)
  t.add(out/'build/quartus-input-manifest.json',arcname='build/quartus-input-manifest.json')
 result={'state':'prepared-for-strict-map-only','candidate':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'inputCount':len(after),'sourceSHA256':after,'sourceManifestSHA256':sha(out/'build/quartus-input-manifest.json'),'changedA2Inputs':changed,'addedInputs':[new],'parentPreparationSHA256':sha(ev/'native-fullcore-preparation-a2.json'),'toolSHA256':sha(Path(__file__)),'proofSHA256':{n:sha(ev/n) for n in ['audio-boundary-results.json','audio-vendor-fifo-results.json']},'limits':'Fresh audio delta only. Original APF/firmware/CPU/FDC/PLL IP/SDC unchanged. No new exceptions or fit queued; mapped scopes/clock/RAM/reset review required. Finite measurement firmware still holds guest.'}
 (ev/'native-audio-r2-preparation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['candidate','archive','archiveSHA256','inputCount']},indent=2))
if __name__=='__main__':main()
