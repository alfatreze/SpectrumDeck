#!/usr/bin/env python3
"""Verify the installed Intel dcfifo model with the actual audio source wrapper."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(cmd,out,negative=None):
 p=subprocess.run(list(map(str,cmd)),cwd=ROOT,text=True,capture_output=True)
 out.write_text(p.stdout+p.stderr)
 if negative:assert p.returncode!=0 and negative in p.stdout,(p.returncode,out)
 else:assert p.returncode==0,(p.returncode,out)
 return p.stdout

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--library',type=Path,required=True);ap.add_argument('--build',type=Path,required=True);a=ap.parse_args();lib=a.library.resolve();out=a.build.resolve();out.mkdir(exist_ok=False)
 assert 'module dcfifo (' in lib.read_text(errors='replace')
 sources=[ROOT/'src/fpga/core'/n for n in ['audio_mixer.sv','audio_control_cdc.sv','cdc_mailbox.sv','reset_release.sv','sync_fifo.sv','sound_i2s.sv']]
 fixtures=[ROOT/'tests'/n for n in ['tb_audio_vendor_fifo.sv','tb_audio_vendor_source.sv']]
 before={str(p.relative_to(ROOT)):sha(p) for p in sources+fixtures}
 profiles={}
 for name,top,mutant in [('fifo','tb_audio_vendor_fifo',None),('source','tb_audio_vendor_source',None),('overlap-negative','tb_audio_vendor_fifo','overlap'),('full-negative','tb_audio_vendor_source','full')]:
  selected=list(sources)
  if mutant:
   rel='sync_fifo.sv' if mutant=='overlap' else 'audio_mixer.sv';p=next(p for p in sources if p.name==rel);s=p.read_text()
   old,new=('    case (read_state)\n      0: if (!empty) begin\n        read_req <= 1;\n        read_state <= READ_DELAY;\n      end', '    if (!empty) begin read_req <= 1; read_state <= READ_DELAY; end\n    case (read_state)') if mutant=='overlap' else ('else if (sample_changed && sample_ready)', 'else if (sample_changed)')
   assert s.count(old)==1,(name,old);p=out/(name+'.sv');p.write_text(s.replace(old,new));selected=[p if x.name==rel else x for x in sources]
  fixture=fixtures[0 if 'fifo'==name or mutant=='overlap' else 1]
  binary=out/(name+'.vvp')
  run(['iverilog','-g2012','-s',top,'-o',binary,fixture]+selected+[lib],out/(name+'-build.log'))
  stdout=run(['vvp',binary],out/(name+'-run.log'),'FIFO ordering' if mutant=='overlap' else 'Latest stationary sample' if mutant=='full' else None)
  profiles[name]={'result':stdout.strip(),'binarySHA256':sha(binary),'fixtureSHA256':sha(fixture),'mutantSHA256':sha(p) if mutant else None}
 for p in sources+fixtures:assert sha(p)==before[str(p.relative_to(ROOT))]
 result={'state':'passed-installed-Intel-FIFO-source-composition','sourceSHA256':before,'library':{'localPath':str(lib),'installedVMPath':'/home/taualpha/intelFPGA_lite/25.1std/quartus/eda/sim_lib/altera_mf.v','SHA256':sha(lib)},'profiles':profiles,'runnerSHA256':sha(Path(__file__)),'evidenceSHA256':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'limits':['Real Intel behavioral dcfifo from installed Quartus Lite25.1std; not placed CycloneV timing/metastability or physical reset proof.','FIFO unit:16isolated samples/4resident entries/stopped-clock queued reset/new epoch.','Mixer source:burst overload/backpressure/latest stable retry/accepted sample ordering/occupied reset; ideal PLL and pass-through filter model. Actual filter composition tested separately.','Audio FIFO is latest-value transport: intermediate unaccepted sample values may coalesce, not a lossless PCM event stream; no audio spectral fidelity/device claim.']}
 (ROOT/'research/companion/diagnostic-target/audio-vendor-fifo-results.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'state':result['state'],'build':str(out),'profiles':list(profiles)}))
if __name__=='__main__':main()
