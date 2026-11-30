#!/usr/bin/env python3
"""Ordinary fitted FIFO input timing, including physical producer duplicates."""
from pathlib import Path
import re,json,hashlib,tarfile
ROOT=Path(__file__).resolve().parents[1]
def main():
 r=ROOT/'build/native-joint-r2-physical-retrieved';out=ROOT/'build/native-joint-r2-audio-fifo-tools-a2';out.mkdir(exist_ok=False)
 clocks={}
 for line in (r/'fitted-map-clock-review/register-clock-sources.txt').read_text().splitlines():
  if line.startswith('REGISTER_CLOCK '):
   _,n,c=line.split(maxsplit=2);clocks[n.strip('{}')]=c.strip('{}')
 source=sorted(n for n in clocks if re.match(r'^core_top:ic\|audio_buffer_[lr]\[',n));target=sorted(n for n in clocks if '|sync_fifo:sync_fifo|' in n and '|altsyncram_m5d1:fifo_ram|' in n and '~porta_datain_reg' in n)
 canonical={re.sub(r'~DUPLICATE(?:[0-9]+)?$','',n) for n in source}
 assert canonical=={'core_top:ic|audio_buffer_'+side+'['+str(i)+']' for side in ['l','r'] for i in range(16)}
 assert len(source)==37 and len(target)==32
 assert all(re.fullmatch(r'core_top:ic\|audio_buffer_[lr]\[[0-9]+\](?:~DUPLICATE[0-9]*)?',n) for n in source)
 assert len({clocks[n] for n in source+target})==1
 s='''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
set failed [catch {
create_timing_netlist
read_sdc
update_timing_netlist
file mkdir ../../audio-physical-fifo-review
proc checked {patterns expected} {
 set nodes [get_registers $patterns];set names {}
 foreach_in_collection n $nodes {lappend names [get_register_info -name $n]}
 if {[lsort $names] ne [lsort $expected]} {error "Unexpected FIFO scope $names"}
 return $nodes
}
'''
 for var,pattern,names in [('producer','ic|audio_buffer_l* ic|audio_buffer_r*',source),('ram','ic|audio_mixer|sync_fifo|dcfifo_component|auto_generated|fifo_ram|*porta_datain_reg*',target)]:
  s+='set '+var+' [checked {'+pattern+'} [list '+''.join('{'+n+'} ' for n in names)+']]\n'
 s+='''foreach model {slow fast} {
 foreach temp {0 85} {
 set_operating_conditions -model $model -temperature $temp -voltage 1100
 update_timing_netlist
 set dir ../../audio-physical-fifo-review/$model-${temp}C
 file mkdir $dir
 foreach check {setup hold} {report_timing -$check -from $producer -to $ram -npaths 32 -detail full_path -file $dir/fifo-$check.rpt}
 }
}
report_sdc -file ../../audio-physical-fifo-review/constraints.rpt
check_timing -file ../../audio-physical-fifo-review/coverage.rpt
delete_timing_netlist
} message]
project_close -dont_export_assignments
if {$failed} {error $message}
'''
 (out/'audit-native-audio-fifo.tcl').write_text(s)
 prep=json.loads((ROOT/'research/companion/diagnostic-target/native-joint-r2-audio-contract-preparation.json').read_text());prep.update(scriptSHA256=hashlib.sha256(s.encode()).hexdigest(),producerRegisters=source,canonicalProducerBits=32,FIFOInputRegisters=target,limits='Ordinary frozen constraints only; exact37physicalproducer/32RAMdatain endpoint check across4corners, includes5verifiedduplicates. No exceptions or source adoption.')
 (out/'audio-physical-fifo-preparation.json').write_text(json.dumps(prep,indent=2)+'\n')
 w=(ROOT/'tools/run_native_physical_audio_contract_review.py').read_text().replace('audio-physical-contract','audio-physical-fifo').replace('audit-native-audio-contract.tcl','audit-native-audio-fifo.tcl').replace('run_native_physical_audio_contract_review.py','run_native_physical_audio_fifo_review.py')
 (out/'run_native_physical_audio_fifo_review.py').write_text(w)
 with tarfile.open(out.with_suffix('.tar.gz'),'w:gz') as t:
  for q in out.iterdir():t.add(q,arcname=q.name)
 print('Prepared37physical(32canonical+5duplicates)producer/32RAMdata endpoints; ordinarySDC')
if __name__=='__main__':main()
