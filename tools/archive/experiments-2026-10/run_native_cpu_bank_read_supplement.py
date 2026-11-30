#!/usr/bin/env python3
"""Run missing read-only CPU/FDC scoped audits on one completed mapped DB."""
import argparse,hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--weak-predicate-audit',action='store_true');p.add_argument('--allow-parallel-quartus',action='store_true');a=p.parse_args();r=a.root.resolve()
    assert json.loads((r/'stage-map/status.json').read_text())['state']=='completed'
    assert json.loads((r/'map-audit-worker/status.json').read_text())['state']=='completed'
    manifest=json.loads((r/'build/quartus-input-manifest.json').read_text())
    inputs=manifest['sourceSHA256']
    def verify():
        for n,h in inputs.items(): assert sha(r/n)==h,n
    verify()
    ps=subprocess.run(['ps','-eo','comm'],capture_output=True,text=True,check=True).stdout.splitlines()
    active=[x.strip() for x in ps if x.strip() in ['quartus_map','quartus_fit','quartus_sta','quartus_cdb','quartus_sh','quartus_stp']]
    assert not active or a.allow_parallel_quartus,active
    out=r/'map-audit-supplement';out.mkdir(exist_ok=False)
    status={'state':'running','startedAtUTC':datetime.now(timezone.utc).isoformat(),'pid':__import__('os').getpid(),'manifestSHA256':sha(r/'build/quartus-input-manifest.json'),'sourceSHA256':inputs,'runnerSHA256':sha(Path(__file__)),'parallelQuartusUserAuthorized':a.allow_parallel_quartus,'activeQuartusProcessesAtStart':active,'purpose':'Read-only mapped CPU/FDC scoped setup and hold reports omitted by the initial general audit worker.'}
    def save(): (out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
    save()
    try:
        names=['audit_cpu_consumers.tcl','audit_fdc_consumers.tcl']
        if a.weak_predicate_audit:names.append('audit_fdc_weak_predicate.tcl')
        for name in names:
            log=out/(name+'.log')
            with log.open('w') as f:
                subprocess.run(['/home/taualpha/intelFPGA_lite/25.1std/quartus/bin/quartus_sta','-t',str(r/name)],cwd=r/'src/fpga',stdout=f,stderr=subprocess.STDOUT,check=True)
            contents=log.read_text(errors='replace')
            assert 'Ignored -post_map option' not in contents,name
            assert 'Error (' not in contents,name
            verify()
        for folder in ['cpu-consumer-review','fdc-consumer-review']:
            assert (r/folder/'scopes.txt').is_file()
        status['state']='completed'
    except Exception as e:
        status.update(state='failed',error=str(e))
        raise
    finally:
        status['completedAtUTC']=datetime.now(timezone.utc).isoformat()
        status['reportSHA256']={str(q.relative_to(r)):sha(q) for folder in [out,r/'cpu-consumer-review',r/'fdc-consumer-review'] for q in folder.rglob('*') if q.is_file() and q.name!='status.json'}
        save()
    print(json.dumps(status,indent=2))

if __name__=='__main__':main()
