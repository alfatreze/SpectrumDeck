#!/usr/bin/env python3
"""Observe actual 56MHz PSRAM pins and compare async vendor requirements."""
import hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    files=[ROOT/'src/fpga/core/psram.sv',ROOT/'tests/tb_psram_timing.sv']
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-psram-review-') as temp:
        work=Path(temp)
        for p in files:shutil.copyfile(p,work/p.name)
        subprocess.run(['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_psram_timing','--Mdir',str(work/'obj'),*[p.name for p in files]],cwd=work,check=True,capture_output=True,text=True,timeout=120)
        run=subprocess.run([str(work/'obj/Vtb_psram_timing')],cwd=work,capture_output=True,text=True,timeout=30)
        subprocess.run(['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_psram_timing','-GCONTENTION_NEGATIVE=1','--Mdir',str(work/'negative'),*[p.name for p in files]],cwd=work,check=True,capture_output=True,text=True,timeout=120)
        negative=subprocess.run([str(work/'negative/Vtb_psram_timing')],cwd=work,capture_output=True,text=True,timeout=30)
        if not negative.returncode or 'PSRAM earliest-drive/release bus contention' not in negative.stdout:raise RuntimeError('Contention monitor did not detect forced FPGA drive')
    if run.returncode or 'PASS PSRAM schedule 16 requests' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
    rows=[[int(x,16) if i==10 else int(x) for i,x in enumerate(line.split()[1:])] for line in run.stdout.splitlines() if line.startswith('PIN ')]
    period=1000/56;ops=[];start=None
    for row in rows:
        edge,busy,adv,ce0,ce1,oe,we,ub,lb,driving,dq,available=row
        selected=not ce0 or not ce1
        if start is None and selected:
            start={'startEdge':edge,'writing':not we,'bank':0 if not ce0 else 1,'mask':[1-ub,1-lb]}
        if start is not None:
            if adv and 'advHighEdge' not in start:start['advHighEdge']=edge
            if not driving and 'addressReleaseEdge' not in start:start['addressReleaseEdge']=edge
            if not oe and 'oeLowEdge' not in start:start['oeLowEdge']=edge
            if start['writing'] and driving and dq==0x39c7 and 'dataStartEdge' not in start:start['dataStartEdge']=edge
            if not selected:
                start['endEdge']=edge
                start['selectedNs']=(edge-start['startEdge'])*period
                start['advPulseNs']=(start['advHighEdge']-start['startEdge'])*period
                start['addressHoldNs']=(start['addressReleaseEdge']-start['advHighEdge'])*period
                if start['writing']:start['dataSetupNs']=(edge-start['dataStartEdge'])*period
                else:start['oeToCaptureNs']=(edge-start['oeLowEdge'])*period
                ops.append(start);start=None
    if len(ops)!=16:raise RuntimeError('Missing operations')
    for op in ops:
        if op['advPulseNs']<7 or op['addressHoldNs']<2 or op['selectedNs']<70:raise RuntimeError('Vendor schedule violation')
        if op['writing'] and (op['selectedNs']<45 or op['dataSetupNs']<20):raise RuntimeError('Write timing violation')
        if not op['writing'] and op['oeToCaptureNs']<20:raise RuntimeError('Read OE timing violation')
    gaps=[(b['startEdge']-a['endEdge'])*period for a,b in zip(ops,ops[1:])]
    if min(gaps)<5:raise RuntimeError('CE high gap violation')
    out=ROOT/'research/baseline-repair/external-memory';out.mkdir(parents=True,exist_ok=True)
    result={'state':'pin-schedule-observation-passed','clockMHz':56,'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},'vendorSource':'https://www.alliancememory.com/wp-content/uploads/AS1C8M16PL-70BIN_AllianceMemory_128M_LP-PSRAM-CellularRAM_x2stack_AS1C8M16PL-70BIN_August2018-v1.0.pdf','vendorRevision':'Rev1.0 August2018 pages5,30,32 and visually reviewed Figure24 page35','negativeControl':negative.stdout.strip(),'model':'Earliest output drive3ns afterOE falls, latest disable7ns afterOE/CE rises; conservative access-valid window70ns afterADV rises; ideal pins' ,'operations':ops,'minimumCeHighGapNs':min(gaps),'limits':['Ideal pins at 56MHz only; no FPGA/board skew','Forced timed read pattern, no write readback or full capacity/retention model','Figure24 visually confirms tAADV begins at ADV falling; model retains more conservative rising reference','No physical power-up delay or config-register sequence qualification','No Pocket hardware or fitted I/O closure']}
    (out/'psram-pin-schedule-review.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS 16 PSRAM operations; CE gap',min(gaps),'ns')
if __name__=='__main__':main()
