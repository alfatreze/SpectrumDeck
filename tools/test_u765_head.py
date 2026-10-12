#!/usr/bin/env python3
"""Exercise actual u765 head-write/reset boundaries with test-only local scope naming."""
import argparse,hashlib,json,re,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    out=args.output.resolve()
    if out.exists():raise RuntimeError('Preserve previous head evidence')
    out.mkdir(parents=True)
    paths=[ROOT/'src/fpga/core/u765.sv',ROOT/'src/fpga/core/track_time_rom.sv',ROOT/'tests/tb_u765_head.sv']
    source=paths[0].read_text()
    ce_start=source.index('end else if (ce) begin')
    assignments={}
    for name,expected in [('hds',8)]:
        hits=list(re.finditer(r'\b'+name+r'\s*<=',source))
        if len(hits)!=expected or any(hit.start()<ce_start for hit in hits):raise SystemExit('Register assignments changed; repeat CE/reset review')
        assignments[name]=[source[:hit.start()].count('\n')+1 for hit in hits]
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-u765-head-') as temp:
        work=Path(temp)
        for p in paths:
            text=p.read_text()
            if p.name=='u765.sv':
                needle='always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers'
                if text.count(needle)!=1:raise SystemExit('Controller scope changed; review fixture')
                text=text.replace(needle,needle.replace('begin\n','begin : fdc_test\n',1))
            (work/p.name).write_text(text)
        logs=[]
        for cmd in [['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_u765_head','--Mdir',str(work/'obj'),*[str(work/p.name) for p in paths]],[str(work/'obj/Vtb_u765_head')]]:
            run=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=120);logs.append(run.stdout+run.stderr);(out/'run.log').write_text('\n'.join(logs))
            if run.returncode:raise SystemExit('\n'.join(logs))
    if 'PASS 16 actual u765 head-write cases' not in logs[-1] or 'real READ_ID packets=2' not in logs[-1]:raise SystemExit('Missing complete fixture marker')
    result={'state':'passed','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'output':logs[-1],'reviewedAssignmentLines':assignments,'limits':['Actual u765 controller and RAM/track ROM; test-only block naming','Every head-write assignment sensitized with seeded state; not full command/DSK ingestion or timing proof','Cadence, synthesized collections, hold relationships and fitted timing require separate review']}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(logs[-1])
if __name__=='__main__':main()
