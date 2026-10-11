#!/usr/bin/env python3
"""Run the actual VHDL CPU reset/restore interface test with GHDL."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--ghdl',default='ghdl')
 parser.add_argument('--runtime-root',type=Path,help='Optional extracted Ubuntu GHDL runtime, without a system install')
 parser.add_argument('--vectors',type=Path,help='Replay production reset/loader vectors through actual CPU')
 parser.add_argument('--output',type=Path,default=ROOT/'build/t80-reset-restore-test')
 args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
 top='tb_t80_reset_vectors' if args.vectors else 'tb_t80_reset_restore'
 if args.vectors:shutil.copyfile(args.vectors,out/'t80-reset-vectors.txt')
 env=dict(os.environ)
 if args.runtime_root:
  runtime=args.runtime_root.resolve();env['LD_LIBRARY_PATH']=str(runtime/'usr/lib/x86_64-linux-gnu');env['GHDL_PREFIX']=str(runtime/'usr/lib/ghdl/mcode')
 sources=[ROOT/'src/fpga/core/T80'/(n+'.vhd') for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']]+[ROOT/'tests'/(top+'.vhd')]
 report={'scope':('Production reset/loader vectors replayed through actual VHDL CPU; no physical timing or APF qualification' if args.vectors else 'Actual VHDL CPU interface; no integrated loader/release or physical timing claim'),'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},'state':'running'}
 commands=[[args.ghdl,'--version'],[args.ghdl,'-a','--std=08','-fsynopsys',*map(str,sources)],[args.ghdl,'-e','--std=08','-fsynopsys',top],[args.ghdl,'-r','--std=08','-fsynopsys',top,'--assert-level=error','--stop-time=20us']]
 outputs=[]
 for command in commands:
  run=subprocess.run(command,cwd=out,env=env,capture_output=True,text=True,timeout=60);outputs.append(run.stdout+run.stderr);report['output']='\n'.join(outputs)
  (out/'run.log').write_text(report['output'])
  if run.returncode:
   report['state']='failed';(out/'results.json').write_text(json.dumps(report,indent=2)+'\n');raise SystemExit(report['output'])
 if ('PASS production reset/loader vectors' if args.vectors else 'PASS actual T80/T80pa') not in report['output']:raise SystemExit('CPU simulation ended without its pass marker')
 if args.vectors:report['vectorsSHA256']=hashlib.sha256(args.vectors.read_bytes()).hexdigest()
 report['state']='passed';(out/'results.json').write_text(json.dumps(report,indent=2)+'\n');print(report['output'])
if __name__=='__main__':main()
