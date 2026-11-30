#!/usr/bin/env python3
"""Fit an already reviewed immutable map; audit four corners, never assemble."""
import argparse,hashlib,importlib.util,json,shutil,subprocess
from pathlib import Path
from datetime import datetime,timezone

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate-root',type=Path,required=True);p.add_argument('--quartus-bin',type=Path,required=True)
    p.add_argument('--verified-inputs',type=Path,required=True);p.add_argument('--prepare-only',action='store_true')
    p.add_argument('--osd',action='store_true',help='Add OSD/guest/audio endpoint scopes to fitted corner reports')
    a=p.parse_args();root=a.candidate_root.resolve();out=root/'build/resource-fit-review'
    if (out/'status.json').exists():raise RuntimeError('Existing fit review must be preserved; choose a separate recovery workflow')
    out.mkdir(parents=True,exist_ok=True)
    hashes=json.loads(a.verified_inputs.read_text());manifest=json.loads((root/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
    if set(hashes)!=set(manifest):raise RuntimeError('Verified input coverage differs from frozen manifest')
    status={'state':'preflight','startedAtUTC':datetime.now(timezone.utc).isoformat(),'completedStages':[],
            'qualification':'Diagnostic physical resource/four-corner baseline and strict review; no assembly/deployment; retained false paths and I/O gaps remain',
            'driverSHA256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'inputSHA256':hashes}
    def save():
        status['updatedAtUTC']=datetime.now(timezone.utc).isoformat();tmp=out/'status.tmp';tmp.write_text(json.dumps(status,indent=2)+'\n');tmp.replace(out/'status.json')
    def verify():
        for name,digest in hashes.items():
            if hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest:raise RuntimeError('Frozen input changed: '+name)
    def replace_once(text,old,new):
        if text.count(old)!=1:raise RuntimeError('Unexpected audit template anchor: '+old)
        return text.replace(old,new,1)
    def stage(name,command):
        verify()
        if name=='fit' and shutil.disk_usage(root).free<1024**3:
            raise RuntimeError('Fit launch requires at least 1GiB free; preserve/recover project data first')
        status.update(state='running',activeStage=name);save()
        with (out/(name+'.log')).open('w') as stream:subprocess.run(command,cwd=root/'src/fpga',stdout=stream,stderr=subprocess.STDOUT,check=True)
        verify();status['completedStages'].append(name);save()
    save()
    try:
        verify()
        flow=json.loads((root/'build/quartus/candidate-flow-status.json').read_text())
        if flow['state']!='completed' or not all(x in flow['completedStages'] for x in ('map','post-map-clock-audit','clock-coverage-gate')):raise RuntimeError('Reviewed map/clock gate incomplete')
        if json.loads((root/'build/quartus/map-status.json').read_text())['state']!='completed':raise RuntimeError('Map incomplete')
        for name in ('tools/run_quartus.py','tools/audit_timing.tcl','tools/run_strict_timing_audit.py'):
            if name not in hashes:raise RuntimeError('Audit dependency not frozen: '+name)
        spec=importlib.util.spec_from_file_location('strict',root/'tools/run_strict_timing_audit.py');helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
        strict=out/'strict-inputs';strict.mkdir();status['strictInputs']=helper.prepare(root,strict)
        base=(root/'tools/audit_timing.tcl').read_text();scripts=[]
        # Build and validate all script anchors BEFORE spending a fit.
        for mode in ('baseline','strict'):
            script=replace_once(base,'set post_map [expr {[lsearch -exact $quartus(args) {--post-map}] >= 0}]','set post_map 0')
            if mode=='strict':script=replace_once(script,'\nread_sdc\n','\nread_sdc "'+str(strict/'strict-apf.sdc')+'"\n')
            script=replace_once(script,'update_timing_netlist\n','foreach model {slow fast} {\nforeach temperature {0 85} {\nset_operating_conditions -model $model -temperature $temperature -voltage 1100\nupdate_timing_netlist\n')
            script=replace_once(script,'set report_dir ../../build/timing-audit','set report_dir "'+str(out/mode)+'/$model-1100mV-${temperature}C"')
            extra=''
            if a.osd:
                extra=r'''set osd [get_registers {ic|osd_cpu_port|*}]
set guest [get_registers {ic|cpu|*}]
set sound [get_registers {ic|turbosound|*}]
set saa [get_registers {ic|saa1099|*}]
set saa_bus [get_registers {ic|saa_write_port|local_*}]
foreach {name nodes} [list osd $osd cpu $guest sound $sound saa $saa saa_bus $saa_bus] {
 if {[get_collection_size $nodes]==0} {error "Missing fitted $name endpoints"}
 puts "FITTED_ENDPOINT_COLLECTION $name [get_collection_size $nodes]"
 foreach check {setup hold} {
  report_timing -$check -from $nodes -npaths 20 -detail full_path -file "$report_dir/$name-output-$check.rpt"
  report_timing -$check -to $nodes -npaths 20 -detail full_path -file "$report_dir/$name-input-$check.rpt"
 }
}
'''
            script=replace_once(script,'delete_timing_netlist\n',extra+'}\n}\ndelete_timing_netlist\n')
            path=out/(mode+'-all-corners.tcl');path.write_text(script);scripts.append((mode,path))
        status['generatedScriptSHA256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for _,p in scripts};save()
        if a.prepare_only:status.update(state='prepared',activeStage=None);return
        for name in ('fit','sta'):stage(name,['python3',str(root/'tools/run_quartus.py'),name,'--quartus-bin',str(a.quartus_bin)])
        for mode,path in scripts:
            stage(mode+'-all-corners',[str(a.quartus_bin/'quartus_sta'),'-t',str(path)])
            for model in ('slow','fast'):
                for temp in (0,85):
                    directory=out/mode/(model+'-1100mV-'+str(temp)+'C')
                    if not all((directory/(name+'.rpt')).is_file() for name in ('clocks','coverage','setup-paths','hold-paths','recovery-paths','removal-paths')):raise RuntimeError('Incomplete corner reports: '+str(directory))
        verify();status.update(state='completed',activeStage=None)
    except Exception as exc:status.update(state='failed',error=str(exc));raise
    finally:save()
if __name__=='__main__':main()
