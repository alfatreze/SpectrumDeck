#!/usr/bin/env python3
"""Test actual TAP navigation staging; TZX player is stubbed, not validated."""
import hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
BASELINE='76d8c4b'
ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/'build/tape-seek-test';out.mkdir(parents=True,exist_ok=True)
    files=[ROOT/'src/fpga/core/tape.sv',ROOT/'tests/tb_tape_seek.sv',ROOT/'tests/tb_tape_seek_equivalence.sv']
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-tape-seek-') as temp:
        work=Path(temp)
        for p in files:shutil.copyfile(p,work/p.name)
        original=subprocess.check_output(['git','show',BASELINE+':src/fpga/core/tape.sv'],cwd=ROOT,text=True)
        original=original.split('endmodule',1)[0]+'endmodule\n'
        original=original.replace('module tape \n','module tape_original \n',1)
        (work/'original.sv').write_text(original)
        logs=[]
        for cmd in [['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_tape_seek','--Mdir',str(work/'obj'),*[str(work/p.name) for p in files]], [str(work/'obj/Vtb_tape_seek')], ['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_tape_seek_equivalence','--Mdir',str(work/'equivalence'),str(work/'original.sv'),*[str(work/p.name) for p in files]], [str(work/'equivalence/Vtb_tape_seek_equivalence')]]:
            run=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=120);logs.append(run.stdout+run.stderr)
            (out/'run.log').write_text('\n'.join(logs))
            if run.returncode:raise SystemExit('\n'.join(logs))
        if 'PASS 64 indexed + 3 boundary TAP seek cases' not in '\n'.join(logs):raise SystemExit('Missing pass marker')
    result={'state':'passed','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},'output':logs[1]+logs[-1],'baselineCommit':BASELINE,'limits':['Actual TAP RTL; internal state seeded to exercise navigation branches','TZX VHDL player stubbed; TZX/CSW playback not qualified','No fitted timing or Pocket hardware qualification']}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(logs[-1])
if __name__=='__main__':main()
