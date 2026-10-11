#!/usr/bin/env python3
"""Exercise actual u765 weak-sector updates with test-only local scope naming."""
import hashlib,json,re,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/'build/u765-weak-test';out.mkdir(parents=True,exist_ok=True)
    paths=[ROOT/'src/fpga/core/u765.sv',ROOT/'src/fpga/core/track_time_rom.sv',ROOT/'tests/tb_u765_weak.sv']
    source=paths[0].read_text()
    ce_start=source.index('end else if (ce) begin')
    assignments={}
    for name,expected in [('i_bytes_to_read',3),('i_seek_pos',5)]:
        hits=list(re.finditer(r'\b'+name+r'\s*<=',source))
        if len(hits)!=expected or any(hit.start()<ce_start for hit in hits):raise SystemExit('Register assignments changed; repeat CE/reset review')
        assignments[name]=[source[:hit.start()].count('\n')+1 for hit in hits]
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-u765-weak-') as temp:
        work=Path(temp)
        for p in paths:
            text=p.read_text()
            if p.name=='u765.sv':
                needle='always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers'
                if text.count(needle)!=1:raise SystemExit('Controller scope changed; review fixture')
                text=text.replace(needle,needle.replace('begin\n','begin : fdc_test\n',1))
            (work/p.name).write_text(text)
        logs=[]
        for cmd in [['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_u765_weak','--Mdir',str(work/'obj'),*[str(work/p.name) for p in paths]],[str(work/'obj/Vtb_u765_weak')]]:
            run=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=120);logs.append(run.stdout+run.stderr);(out/'run.log').write_text('\n'.join(logs))
            if run.returncode:raise SystemExit('\n'.join(logs))
    if 'PASS 126 weak-sector' not in logs[-1]:raise SystemExit('Missing complete fixture marker')
    result={'state':'passed','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'output':logs[-1],'reviewedAssignmentLines':assignments,'limits':['Actual u765 controller and RAM/track ROM; test-only block naming','Internal state seeded; not complete DSK ingestion or APF transport','Cadence, synthesized collections, hold relationships and fitted timing require separate review']}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(logs[-1])
if __name__=='__main__':main()
