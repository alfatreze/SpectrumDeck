#!/usr/bin/env python3
"""Exercise actual u765 head-write/reset boundaries with test-only local scope naming."""
import argparse,hashlib,json,re,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument("--ram-response",action="store_true");parser.add_argument("--stale-response-negative",action="store_true");parser.add_argument("--predicate-experiment",action="store_true");args=parser.parse_args()
    if args.stale_response_negative and not args.ram_response:raise RuntimeError("Negative requires actual RAM response fixture")
    if args.predicate_experiment and args.stale_response_negative:raise RuntimeError('Word corruption is not tag corruption; use predicate-specific negative fixture')
    out=args.output.resolve()
    if out.exists():raise RuntimeError('Preserve previous head evidence')
    out.mkdir(parents=True)
    paths=[ROOT/'src/fpga/core/u765.sv',ROOT/'src/fpga/core/track_time_rom.sv',ROOT/('tests/tb_u765_head_ram_response.sv' if args.ram_response else 'tests/tb_u765_head.sv')]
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
                if args.predicate_experiment:
                    from prepare_u765_offset_predicate import transform
                    text=transform(text)
                needle='always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers'
                if text.count(needle)!=1:raise SystemExit('Controller scope changed; review fixture')
                text=text.replace(needle,needle.replace('begin\n','begin : fdc_test\n',1))
            if args.predicate_experiment and p.name=='tb_u765_head_ram_response.sv':
                old="dut.image_track_offsets[12]=16'(!fresh);dut.image_track_offsets[0]=16'(fresh);"
                assert text.count(old)==1
                text=text.replace(old,"dut.image_track_offsets[12]={1'(!fresh),16'(!fresh)};dut.image_track_offsets[0]={1'(fresh),16'(fresh)};")
            if args.stale_response_negative and p.name=='tb_u765_head_ram_response.sv':
                needle='   // STALE_RESPONSE_NEGATIVE_ANCHOR'
                assert text.count(needle)==1
                text=text.replace(needle,needle+"\n   dut.image_track_offsets_in=16'(1);")
            (work/p.name).write_text(text)
            (out/p.name).write_text(text)
        logs=[]
        for cmd in [['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_u765_head','--Mdir',str(work/'obj'),*[str(work/p.name) for p in paths]],[str(work/'obj/Vtb_u765_head')]]:
            run=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=120);logs.append(run.stdout+run.stderr);(out/'run.log').write_text('\n'.join(logs))
            if run.returncode:
                if args.stale_response_negative and cmd[0].endswith('/Vtb_u765_head') and '%Fatal:' in logs[-1] and 'RAM fresh zero response was not consumed at next edge' in logs[-1]:
                    result={'state':'expected-stale-response-counterexample','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'output':logs[-1],'qualification':'Test-only stale RAM-response injection; production RAM/clock behavior unchanged'}
                    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(logs[-1]);return
                raise SystemExit('\n'.join(logs))
    if args.stale_response_negative:raise SystemExit('Expected stale response counterexample missing')
    if args.ram_response and 'RAM response first consumption cases=2 at next parent edge' not in logs[-1]:raise SystemExit('Missing RAM first-consumption coverage')
    if 'PASS 16 actual u765 head-write cases' not in logs[-1] or 'real READ_ID packets=2' not in logs[-1]:raise SystemExit('Missing complete fixture marker')
    result={'state':'passed','predicateExperiment':args.predicate_experiment,'generatedSHA256':{p.name:hashlib.sha256((out/p.name).read_bytes()).hexdigest() for p in paths},'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'output':logs[-1],'reviewedAssignmentLines':assignments,'limits':['Actual u765 controller and RAM/track ROM; test-only block naming','Every head-write assignment sensitized with seeded state; not full command/DSK ingestion or timing proof','Cadence, synthesized collections, hold relationships and fitted timing require separate review']}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(logs[-1])
if __name__=='__main__':main()
