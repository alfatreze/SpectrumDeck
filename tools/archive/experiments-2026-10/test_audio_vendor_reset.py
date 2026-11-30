#!/usr/bin/env python3
"""Bind reset phase checks to the installed selected Intel dcfifo model."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--library',type=Path,required=True);ap.add_argument('--build',type=Path,required=True);a=ap.parse_args();out=a.build.resolve();out.mkdir(exist_ok=False);lib=a.library.resolve()
 fixture=ROOT/'tests/tb_audio_vendor_reset.sv';rtl=[ROOT/'src/fpga/core/sync_fifo.sv',ROOT/'src/fpga/core/reset_release.sv'];outputs={}
 original=lib.read_text(encoding='latin-1');assert original.count('sync_rdaclr <= sync_rdaclr_pre;')==2
 mutated=out/'vendor-early-clear-mutant.v';mutated.write_text(original.replace('sync_rdaclr <= sync_rdaclr_pre;',"sync_rdaclr <= 1'b0;"),encoding="latin-1")
 for name,model,negative in [('normal',lib,False),('early-clear-negative',mutated,True)]:
  binary=out/(name+'.vvp');p=subprocess.run(['iverilog','-g2012','-s','tb_audio_vendor_reset','-o',str(binary),str(fixture)]+list(map(str,rtl))+[str(model)],cwd=ROOT,capture_output=True,text=True);(out/(name+'-compile.log')).write_text(p.stdout+p.stderr);assert p.returncode==0,p.stderr
  p=subprocess.run(['vvp',str(binary)],capture_output=True,text=True);(out/(name+'-run.log')).write_text(p.stdout+p.stderr)
  if negative:assert p.returncode and 'Read clear release edge mismatch' in p.stdout,p.stdout
  else:assert not p.returncode and 'PASS actual vendor' in p.stdout,p.stdout
  outputs[name]=p.stdout.strip()
 result={'state':'passed-vendor-two-stage-clear-phase-proof','outputs':outputs,'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in [fixture,*rtl,Path(__file__)]},'vendorModelSHA256':sha(lib),'evidenceSHA256':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'limits':'Actual installed Intel behavioral model and selected LOWLATENCY branch;64 reset phases/2087 edge checks/stopped individual or both clocks. Not analog metastability/MTBF/physical clear distribution/device proof. Only four mapped vendor clear synchronizer pins are comparison candidates; functional resets and stage D paths remain timed.'}
 (ROOT/'research/companion/diagnostic-target/audio-vendor-reset-results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'state':result['state'],'outputs':outputs}))
if __name__=='__main__':main()
