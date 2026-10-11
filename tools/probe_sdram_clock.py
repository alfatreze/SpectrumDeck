#!/usr/bin/env python3
"""Read-only post-map SDRAM clock probe; no external I/O budget invented."""
import argparse,hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--candidate-root',type=Path,required=True);p.add_argument('--quartus-bin',type=Path,required=True);p.add_argument('--core-sdc',type=Path,help='Review supplied core SDC through an external APF copy');p.add_argument('--recovery',action='store_true');a=p.parse_args()
    root=a.candidate_root.resolve();out=root/('build/sdram-clock-qualified' if a.core_sdc else 'build/sdram-clock-probe');out=out.with_name(out.name+'-recovery') if a.recovery else out;out.mkdir(parents=True,exist_ok=True)
    m=json.loads((root/'build/quartus-input-manifest.json').read_text())['sourceSHA256'];before={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in m}
    status={'state':'running','startedAtUTC':datetime.now(timezone.utc).isoformat(),'qualification':'post-map output clock identity/waveform only; no I/O delays/board model/fitted closure'}
    def save():(out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
    save()
    try:
        if any(p!='src/fpga/ap_core.qsf' and m[p]!=before[p] for p in m):raise RuntimeError('Frozen source changed')
        tcl=r'''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
create_timing_netlist -post_map
read_sdc
set capture [get_registers {ic|ram|read_data*}]
set data [get_registers {ic|ram|data[*]}]
set clocks [get_pins {ic|ram|read_data[*]|clk}]
set source [get_pins {ic|ram|read_data[0]|clk}]
set output [get_ports {dram_clk}]
foreach {label nodes expected} [list capture $capture 16 data $data 16 clocks $clocks 16 source $source 1 output $output 1] {
 puts "SDRAM_CLOCK_COLLECTION $label [get_collection_size $nodes]"
 if {[get_collection_size $nodes]!=$expected} {error "Unexpected SDRAM clock probe collection: $label"}
}
foreach_in_collection pin $clocks {puts "SDRAM_CAPTURE_CLOCK_PIN [get_pin_info -name $pin]"}
# Same clk net feeds read_data and DDIO outclock in the actual controller;
# DDIO high=0/low=1 forwards its inversion. This is a diagnostic clock only.
create_generated_clock -name spectrumdeck_sdram_probe -source $source -invert $output
update_timing_netlist
report_clocks -file "OUT/clocks.rpt"
report_sdc -file "OUT/constraints.rpt"
check_timing -file "OUT/coverage.rpt"
foreach check {setup hold} {
 report_timing -$check -from $capture -to $data -npaths 20 -detail full_path -file "OUT/capture-transfer-$check.rpt"
}
delete_timing_netlist
project_close
'''.replace('OUT',str(out))
        if a.core_sdc:
            supplied=out/'qualified-core.sdc';supplied.write_bytes(a.core_sdc.read_bytes())
            apf=(root/'src/fpga/apf/apf_constraints.sdc').read_text();load='read_sdc "core/core_constraints.sdc"'
            if apf.count(load)!=1:raise RuntimeError('Unexpected APF SDC load')
            override=out/'qualified-apf.sdc';override.write_text(apf.replace(load,f'read_sdc "{supplied}"'))
            tcl=tcl.replace('read_sdc\n',f'read_sdc "{override}"\n').replace('create_generated_clock -name spectrumdeck_sdram_probe -source $source -invert $output','')
            status['suppliedCoreSDCSHA256']=hashlib.sha256(supplied.read_bytes()).hexdigest()
        script=out/'probe.tcl';script.write_text(tcl)
        with (out/'timequest.log').open('w') as log:subprocess.run([str(a.quartus_bin/'quartus_sta'),'-t',str(script)],cwd=root/'src/fpga',stdout=log,stderr=subprocess.STDOUT,check=True)
        report=(out/'clocks.rpt').read_text()
        for name in ('core_top:ic|ce_7mp','core_top:ic|pix_clk','core_top:ic|pix_clk_90'):
            if not any(line.split(';')[1].strip()==name for line in report.splitlines() if line.startswith(';')):raise RuntimeError('Existing generated clock changed: '+name)
        name='spectrumdeck_sdram' if a.core_sdc else 'spectrumdeck_sdram_probe'
        row=next(line for line in report.splitlines() if line.startswith(';') and line.split(';')[1].strip()==name)
        fields=[x.strip() for x in row.split(';')[1:-1]]
        for index,expected in ((2,1000/112),(4,1000/112/2),(5,1000/112)):
            if abs(float(fields[index])-expected)>0.02:raise RuntimeError('Unexpected SDRAM clock waveform')
        if 'Ignored filter' in (out/'timequest.log').read_text():raise RuntimeError('Ignored endpoint filter')
        status['verifiedClockRow']=row
        after={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in m}
        if before!=after:raise RuntimeError('Candidate changed during probe')
        status.update(state='completed',unchangedInputs=len(m),inputSHA256=after,reportSHA256={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file() and p.name!='status.json'})
    except Exception as exc:status.update(state='failed',error=str(exc));raise
    finally:status['updatedAtUTC']=datetime.now(timezone.utc).isoformat();save()
if __name__=='__main__':main()
