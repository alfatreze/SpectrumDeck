#!/usr/bin/env python3
"""Run actual SDRAM RTL against an original bounded vendor-timing model."""
import hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    files=[ROOT/'src/fpga/core/sdram.sv',ROOT/'tests/tb_sdram_command_timing.sv',ROOT/'tests/tb_sdram_vendor.sv']
    out=ROOT/'build/sdram-vendor-test';out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-sdram-vendor-') as temp:
        work=Path(temp)
        for p in files:shutil.copyfile(p,work/p.name)
        commands=[['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_sdram_vendor','--Mdir',str(work/'obj'),*[p.name for p in files]],[str(work/'obj/Vtb_sdram_vendor')]]
        logs=[]
        for cmd in commands:
            r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=120);logs.append(r.stdout+r.stderr)
            (out/'run.log').write_text('\n'.join(logs))
            if r.returncode:raise SystemExit(logs[-1])
        positive=logs[-1]
        if 'PASS vendor model' not in positive:raise SystemExit('Missing pass marker')
        source=files[0].read_text()
        mutants={
            'cas2':("CAS_LATENCY         = 3'd3", "CAS_LATENCY         = 3'd2",'Wrong mode'),
            'rising_capture':("{1'b1, read_transfer}","{1'b1, SDRAM_DQ}",'Read mismatch'),
            'relay_without_ready_delay':('data_ready_delay[CAS_LATENCY+1] <= 1;', 'data_ready_delay[CAS_LATENCY] <= 1;', 'Read mismatch'),
            'two_edge_activate':('STATE_OPEN_1: state <= STATE_OPEN_2;','STATE_OPEN_1: state <= STATE_OPEN_3;','tRCD violation'),
            'deferred_idle_refresh':('if(refresh_count >= cycles_per_refresh)','if(refresh_count >= (cycles_per_refresh<<1))','Refresh interval exceeds'),
        }
        negatives={}
        for name,(old,new,expected) in mutants.items():
            if source.count(old)!=1:raise RuntimeError('Mutation target changed: '+name)
            (work/'sdram.sv').write_text(source.replace(old,new))
            subprocess.run(commands[0],cwd=work,capture_output=True,text=True,timeout=120,check=True)
            r=subprocess.run(commands[1],cwd=work,capture_output=True,text=True,timeout=30)
            if not r.returncode or expected not in r.stdout+r.stderr:raise RuntimeError('Negative control not detected: '+name)
            negatives[name]={'detected':True,'expectedFailure':expected,'output':r.stdout+r.stderr}
    result={'state':'passed','sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},'output':positive,'negativeControls':negatives,'limits':['Original bounded behavioral model, not vendor simulation IP','Ideal DDIO/pins; no PCB/FPGA propagation or electrical model','Four banks and bounded rows/columns; not full 64MB address qualification','No fitted I/O timing or actual Pocket qualification']}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(positive);print('Detected '+str(len(negatives))+' deliberate timing regressions')
if __name__=='__main__':main()
