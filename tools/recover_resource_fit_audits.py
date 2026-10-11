#!/usr/bin/env python3
"""Reuse a completed fit/STA; recover reporting only with an exact TAP scope.

No Quartus fit, source/SDC mutation, or assembly is performed. Original failed
scripts/status/reports remain unchanged. An independently inspected fitted-node
probe must qualify the original five TAP bits plus the duplicated bit 2.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate-root',type=Path,required=True)
    p.add_argument('--quartus-bin',type=Path,required=True)
    p.add_argument('--probe-log',type=Path,required=True)
    p.add_argument('--prepare-only',action='store_true')
    a=p.parse_args();r=a.candidate_root.resolve();original=r/'build/resource-fit-review'
    out=r/'build/resource-fit-review-recovery'
    if out.exists():raise RuntimeError('Preserve existing recovery attempt')
    previous=json.loads((original/'status.json').read_text())
    if previous['state']!='failed' or previous.get('activeStage')!='baseline-all-corners' or previous['completedStages']!=['fit','sta']:
        raise RuntimeError('Recovery requires the preserved audit failure after successful fit/STA')
    hashes=previous['inputSHA256']
    if set(hashes)!=set(json.loads((r/'build/quartus-input-manifest.json').read_text())['sourceSHA256']):
        raise RuntimeError('Frozen manifest coverage differs')
    def verify():
        for n,h in hashes.items():
            if sha(r/n)!=h:raise RuntimeError('Frozen source changed: '+n)
    verify()
    text=a.probe_log.read_text()
    prefix='core_top:ic|smart_tape:tape|tape:tape|seek_index'
    expected={prefix+f'[{i}]' for i in range(5)}|{prefix+'[2]~DUPLICATE'}
    names={l.removeprefix('FITTED_NODE ') for l in text.splitlines() if l.startswith('FITTED_NODE ')}
    if names!=expected or 'FITTED_SCOPE ic|tape|tape|seek_index* 6' not in text or 'Timing Analyzer was successful' not in text:
        raise RuntimeError('Fitted-node probe is not the inspected six-register TAP scope')
    fit_report=(r/'src/fpga/output_files/ap_core.fit.rpt').read_text(encoding='latin-1')
    if not any(prefix+'[2]' in l and 'Duplicated' in l and prefix+'[2]~DUPLICATE' in l for l in fit_report.splitlines()):
        raise RuntimeError('Physical duplication evidence missing')
    scripts=[]
    guard='if {[get_collection_size $tape_index] != 5} { error "Expected five staged TAP index registers" }'
    new='set qualified_tape_names [list '+' '.join('{'+n+'}' for n in sorted(names))+']\n'
    new+='set actual_tape_names {}\nforeach_in_collection n $tape_index {lappend actual_tape_names [get_register_info -name $n]}\n'
    new+='if {[lsort $actual_tape_names] ne [lsort $qualified_tape_names]} {error "Fitted TAP scope differs from qualified original bits and duplicate"}\n'
    new+='puts "QUALIFIED_FITTED_TAP_SCOPE $actual_tape_names"'
    for mode in ('baseline','strict'):
        src=original/(mode+'-all-corners.tcl')
        if sha(src)!=previous['generatedScriptSHA256'][src.name]:raise RuntimeError('Original audit script changed')
        script=src.read_text()
        if script.count(guard)!=1 or script.count(str(original/mode)+'/')!=1:
            raise RuntimeError('Unexpected original TAP guard/output anchor')
        script=script.replace(guard,new).replace(str(original/mode)+'/',str(out/mode)+'/')
        scripts.append((mode,script))
    out.mkdir()
    status={'state':'prepared','startedAtUTC':datetime.now(timezone.utc).isoformat(),'completedStages':[],
            'reusedStages':['fit','sta'],'inputSHA256':hashes,'originalStatusSHA256':sha(original/'status.json'),
            'probeSHA256':sha(a.probe_log),'qualifiedTapNames':sorted(names),'driverSHA256':sha(Path(__file__)),
            'qualification':'Reporting recovery only; exact physical duplication guard; unchanged constraints; no fit/assembly/closure claim'}
    def save():
        status['updatedAtUTC']=datetime.now(timezone.utc).isoformat()
        tmp=out/'status.tmp';tmp.write_text(json.dumps(status,indent=2)+'\n');tmp.replace(out/'status.json')
    save()
    try:
        for mode,script in scripts:(out/(mode+'-all-corners.tcl')).write_text(script)
        status['scriptSHA256']={mode:sha(out/(mode+'-all-corners.tcl')) for mode,_ in scripts};save()
        if a.prepare_only:return
        for mode,_ in scripts:
            verify();status.update(state='running',activeStage=mode+'-all-corners');save()
            with (out/(mode+'-all-corners.log')).open('w') as log:
                subprocess.run([str(a.quartus_bin/'quartus_sta'),'-t',str(out/(mode+'-all-corners.tcl'))],
                               cwd=r/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
            verify()
            for model in ('slow','fast'):
                for temp in (0,85):
                    d=out/mode/f'{model}-1100mV-{temp}C'
                    for name in ('clocks','coverage','setup-paths','hold-paths','recovery-paths','removal-paths','osd-input-setup','cpu-input-setup','sound-input-setup','saa-input-setup'):
                        if not (d/(name+'.rpt')).is_file():raise RuntimeError('Missing corner report: '+str(d/name))
            status['completedStages'].append(mode+'-all-corners');save()
        verify();status.update(state='completed',activeStage=None,reportSHA256={str(f.relative_to(r)):sha(f) for f in out.rglob('*') if f.is_file() and f.name!='status.json'});save()
    except Exception as e:status.update(state='failed',error=str(e));save();raise

if __name__=='__main__':main()
