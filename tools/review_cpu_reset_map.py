#!/usr/bin/env python3
"""Read-only baseline/strict post-map CPU reset audit; never physical sign-off."""
import argparse, hashlib, json, subprocess
from datetime import datetime, timezone
from pathlib import Path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-root',type=Path,required=True)
    parser.add_argument('--quartus-bin',type=Path,required=True)
    args=parser.parse_args();root=args.candidate_root.resolve()
    out=root/'build/cpu-reset-map-review';out.mkdir(parents=True,exist_ok=True)
    status={'state':'running','startedAtUTC':datetime.now(timezone.utc).isoformat(),'qualification':'post-map estimates only; retained false paths and I/O gaps'}
    def save(): (out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
    save()
    try:
        manifest=json.loads((root/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
        def verify():
            changed=[{'path':p,'before':h,'after':hashlib.sha256((root/p).read_bytes()).hexdigest()} for p,h in manifest.items() if hashlib.sha256((root/p).read_bytes()).hexdigest()!=h]
            if any(p['path']!='src/fpga/ap_core.qsf' for p in changed): raise RuntimeError('Non-QSF candidate input changed: '+str(changed))
            return {'verifiedFiles':len(manifest),'changedFiles':changed}
        status['verificationBefore']=verify()
        user=root/'src/fpga/core/core_constraints.sdc';apf=root/'src/fpga/apf/apf_constraints.sdc'
        lines=user.read_text().splitlines();removed=[s for s in lines if s.lstrip().startswith('set_multicycle_path ')]
        if len(removed)!=36:raise RuntimeError('Legacy multicycle set changed; review before audit')
        strict=out/'strict-user.sdc';strict.write_text('\n'.join(s for s in lines if s not in removed)+'\n')
        needle='read_sdc "core/core_constraints.sdc"';base=apf.read_text()
        if base.count(needle)!=1:raise RuntimeError('Unexpected APF SDC include')
        (out/'strict-apf.sdc').write_text(base.replace(needle,f'read_sdc "{strict}"'))
        (out/'removed-multicycles.txt').write_text('\n'.join(removed)+'\n')
        script='''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
set output "OUTPUT"
foreach mode {baseline strict} {
 create_timing_netlist -post_map
 if {$mode eq "baseline"} {read_sdc} else {read_sdc "$output/strict-apf.sdc"}
 update_timing_netlist
 set dir "$output/$mode"
 file mkdir $dir
 set chain [get_registers {ic|cpu_functional_release|release_pipe*}]
 set final [get_registers "ic|cpu_functional_release|release_pipe\\[2\\]"]
 set cpu [get_registers {ic|cpu|*}]
 puts "RESET_COLLECTIONS $mode [get_collection_size $chain] [get_collection_size $final] [get_collection_size $cpu]"
 if {[get_collection_size $chain]!=3 || [get_collection_size $final]!=1 || [get_collection_size $cpu]==0} {error "Reset collections changed"}
 report_sdc -file "$dir/constraints.rpt"
 foreach check {setup hold recovery removal} {
  report_timing -$check -to $chain -npaths 20 -detail full_path -file "$dir/input-$check.rpt"
  report_timing -$check -from $final -to $cpu -npaths 20 -detail full_path -file "$dir/consumers-$check.rpt"
 }
 delete_timing_netlist
}
project_close
'''.replace('OUTPUT',str(out))
        tcl=out/'review.tcl';tcl.write_text(script)
        with (out/'timequest.log').open('w') as log:
            subprocess.run([str(args.quartus_bin/'quartus_sta'),'-t',str(tcl)],cwd=root/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
        status['verificationAfter']=verify()
        status['reportSHA256']={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file() and p.name!='status.json'}
        status['state']='completed'
    except Exception as exc:
        status.update(state='failed',error=str(exc));raise
    finally:
        status['updatedAtUTC']=datetime.now(timezone.utc).isoformat();save()
if __name__=='__main__':main()
