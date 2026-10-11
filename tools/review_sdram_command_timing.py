#!/usr/bin/env python3
"""Observe actual SDRAM commands at ideal DDIO edges; diagnose vendor limits."""
import hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
BASELINE='4c6df3b'
ROOT=Path(__file__).resolve().parents[1]
def main():
    files=[ROOT/'src/fpga/core/sdram.sv',ROOT/'tests/tb_sdram_command_timing.sv']
    out=ROOT/'research/baseline-repair/external-memory';out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-sdram-observation-') as temp:
        work=Path(temp)
        for p in files:shutil.copyfile(p,work/p.name)
        baseline_source=subprocess.check_output(['git','show',BASELINE+':src/fpga/core/sdram.sv'],cwd=ROOT)
        (work/'sdram.sv').write_bytes(baseline_source)
        subprocess.run(['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_sdram_command_timing','--Mdir',str(work/'obj'),*[p.name for p in files]],cwd=work,check=True,capture_output=True,text=True)
        log=subprocess.check_output([str(work/'obj/Vtb_sdram_command_timing')],cwd=work,text=True,timeout=30)
    if 'PASS command observation' not in log:raise RuntimeError('Incomplete observation')
    commands=[];release=None
    for line in log.splitlines():
        fields=line.split()
        if fields[0]=='RELEASE':release=int(fields[1])
        if fields[0]=='CMD':commands.append({'edge':int(fields[1]),'timePs':int(fields[2]),'command':fields[3],'address':fields[4]})
    period=1000/112
    active=next(c for c in commands if c['command']=='011')
    read=next(c for c in commands if c['command']=='101')
    refresh=[c for c in commands if c['command']=='001']
    first_precharge=next(c for c in commands if c['command']=='010')
    observations={'clockPeriodNs':period,'casLatency':2,
      'activateToReadCycles':read['edge']-active['edge'],
      'activateToReadNs':(read['edge']-active['edge'])*period,
      'startupRefreshSpacingNs':(refresh[1]['edge']-refresh[0]['edge'])*period,
      'resetReleaseToPrechargeNs':(first_precharge['edge']-release)*period}
    result={'state':'observation-completed-vendor-mismatches-found','baselineCommit':BASELINE,'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(baseline_source if p==files[0] else p.read_bytes()).hexdigest() for p in files},
      'vendorSource':'https://www.alliancememory.com/wp-content/uploads/20180115_AllianceMemory_512M_LPSDRAM_AS4C32M16MSA-6BINTR_rev1.0_Dec2017.pdf',
      'vendorRevision':'Rev 1.0 December 2017, pages 5 and 16',
      'observations':observations,'vendorLimitsNs':{'cas2MinPeriod':12,'activateToReadMin':18,'autoRefreshPeriodMin':80,'powerUpWaitMin':200000},
      'commands':commands,'limits':['Ideal inverted DDIO stub; no FPGA/PCB propagation','No SDRAM data model or capture validation','Reset-release delay is not total physical power-up time; APF preceding wait must be included','No timing closure or Pocket qualification']}
    (out/'sdram-command-observation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(observations,indent=2))
if __name__=='__main__':main()
