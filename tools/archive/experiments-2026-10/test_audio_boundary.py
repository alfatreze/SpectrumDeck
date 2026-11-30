#!/usr/bin/env python3
"""Audio CDC/reset source composition; PLL/FIFO models are explicitly synthetic."""
import argparse, hashlib, json, shutil, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(cmd,cwd,log,expect=0):
 p=subprocess.run(cmd,cwd=cwd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 log.write_text(p.stdout)
 if expect==0:assert p.returncode==0,(cmd,p.returncode,str(log))
 else:assert p.returncode!=0,(cmd,'negative passed unexpectedly',str(log))
 return p.stdout

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--build',type=Path,default=ROOT/'build/audio-boundary-proof');a=ap.parse_args();out=a.build.resolve();out.mkdir(exist_ok=False)
 files=[ROOT/'tests/tb_audio_control_cdc.sv',ROOT/'tests/tb_audio_boundary.sv']+[ROOT/'src/fpga/core'/n for n in ['audio_mixer.sv','audio_control_cdc.sv','cdc_mailbox.sv','reset_release.sv','sync_fifo.sv','sound_i2s.sv']]+list((ROOT/'src/fpga/core/filters').glob('*.sv'))
 bindings=[ROOT/'src/fpga/core/core_top.sv',ROOT/'src/fpga/core/audio.qip']
 sourcehash={str(p.relative_to(ROOT)):sha(p) for p in files+bindings}

 import re
 top=(ROOT/'src/fpga/core/core_top.sv').read_text()
 instance=re.search(r'  audio_mixer #\(.*?\n  \);',top,re.S).group()
 binding=out/'top-audio-binding.sv'
 binding.write_text("module top_audio_binding;\nwire clk_74b,clk_aud,clk_pico,reset_n;wire [63:0] status;wire [15:0] audio_buffer_l,audio_buffer_r;wire audio_mclk,audio_lrck,audio_dac;\n"+instance+"\nendmodule\nmodule audio_mixer #(parameter DW=16,STEREO=1)(input clk_74b,clk_audio,control_clk,reset,input [3:0] vol_att,input [1:0] mix,input is_signed,input [15:0] core_l,core_r,output audio_mclk,audio_lrck,audio_dac);endmodule\n")
 run(['iverilog','-g2012','-s','top_audio_binding','-o',str(out/'binding.vvp'),str(binding)],ROOT,out/'binding-build.log')

 unit=[ROOT/'tests/tb_audio_control_cdc.sv']+[ROOT/'src/fpga/core'/n for n in ['audio_control_cdc.sv','cdc_mailbox.sv','reset_release.sv']]
 run(['iverilog','-g2012','-s','tb_audio_control_cdc','-o',str(out/'unit.vvp')]+list(map(str,unit)),ROOT,out/'unit-build.log')
 unitlog=run(['vvp',str(out/'unit.vvp')],ROOT,out/'unit-run.log');assert 'PASS audio control' in unitlog
 negative=out/'cdc_mailbox-mutant.sv';s=(ROOT/'src/fpga/core/cdc_mailbox.sv').read_text();assert s.count('dst_data <= held_data;')==1;negative.write_text(s.replace('dst_data <= held_data;','dst_data <= held_data ^ 1;'))
 run(['iverilog','-g2012','-s','tb_audio_control_cdc','-o',str(out/'negative.vvp')]+list(map(str,unit[:-2]))+[str(negative),str(unit[-1])],ROOT,out/'unit-negative-build.log')
 neg=run(['vvp',str(out/'negative.vvp')],ROOT,out/'unit-negative-run.log',1);assert 'Torn or stale control word' in neg
 profiles={}
 for name,mutant in [('normal',False),('lock-reset-negative',True)]:
  # GNU Make rejects spaces in build paths, so stage exact source copies in temp.
  stage=Path(tempfile.mkdtemp(prefix='spectrumdeck-audio-'+name+'-'))
  selected=[p for p in files if p.name!='tb_audio_control_cdc.sv']
  for p in selected:shutil.copy2(p,stage/p.name)
  if mutant:
   p=stage/'audio_mixer.sv';s=p.read_text();assert s.count('!reset && audio_locked')==1;p.write_text(s.replace('!reset && audio_locked','!reset'))
  run(['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_audio_boundary','--Mdir','obj']+[p.name for p in selected],stage,out/(name+'-build.log'))
  log=run([str(stage/'obj/Vtb_audio_boundary')],stage,out/(name+'-run.log'),1 if mutant else 0)
  assert ('Lock-loss reset failed' if mutant else 'PASS audio mixer') in log
  profiles[name]={'stage':str(stage),'stagedSourceSHA256':{p.name:sha(p) for p in stage.glob('*.sv')},'binarySHA256':sha(stage/'obj/Vtb_audio_boundary')}
 for p in files+bindings:assert sha(p)==sourcehash[str(p.relative_to(ROOT))]
 tool={}
 for n,args in [('iverilog',['-V']),('vvp',['-V']),('verilator',['--version'])]:
  path=Path(shutil.which(n));p=subprocess.run([str(path)]+args,text=True,capture_output=True);tool[n]={'path':str(path),'binarySHA256':sha(path.resolve()),'version':(p.stdout+p.stderr).splitlines()[:2]}
 result={'state':'passed-source-composition-not-physical-closure','unitResult':unitlog.strip(),'sourceSHA256':sourcehash,'profiles':profiles,'tool':tool,'runnerSHA256':sha(Path(__file__)),'buildEvidenceSHA256':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'limits':['Control test: actual mailbox/reset logic, all128words/latest-value coalescing/stopped clocks/in-flight reset; one interrupted transfer may be discarded by joint reset.','Integrated test: actual mixer/filter/FIFO wrapper/I2S, ideal PLL/lock and simplified unbounded FIFO model, Verilator two-state semantics.','No vendor PLL/FIFO timing, metastability, overflow/rate guarantee, all filter numerical states, full-top integration or on-device/physical acceptance.','Synchronized local reset release and bounded CDC max/min contracts must be mapped/fitted; no timing exception added.','PLL reset is explicit host reset; loss of lock holds local audio reset, automatic PLL relock is not guaranteed.']}
 (ROOT/'research/companion/diagnostic-target/audio-boundary-results.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'state':result['state'],'build':str(out),'profiles':list(profiles)}))
if __name__=='__main__':main()
