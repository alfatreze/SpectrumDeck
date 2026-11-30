#!/usr/bin/env python3
"""Generate an exact audio-r2 in-memory STA comparison, never change SDC files."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def short(n):return re.sub(r'(^|\|)[^|:]+:',r'\1',n)
def main():
 raw=ROOT/'build/native-audio-r2-map-retrieved';ev=ROOT/'research/companion/diagnostic-target'
 manifest=json.loads((raw/'audio-r2-archive-manifest.json').read_text())
 for n,h in manifest['evidenceSHA256'].items():assert sha(raw/n)==h,n
 proof=json.loads((ev/'audio-native-mailbox-a2-age-test-results.json').read_text());assert proof['state']=='passed'
 for n in ['src/fpga/core/cdc_mailbox.sv','src/fpga/core/reset_release.sv']:assert sha(raw/n)==proof['sourceSHA256'][n]==sha(ROOT/n),n
 clocks={}
 for l in (raw/'map-clock-review/register-clock-sources.txt').read_text().splitlines():
  if l.startswith('REGISTER_CLOCK '):
   _,n,c=l.split(maxsplit=2);clocks[n.strip('{}')]=c.strip('{}')
 scope='core_top:ic|audio_mixer:audio_mixer|audio_control_cdc:control_crossing|cdc_mailbox:settings'
 groups={k:sorted(n for n in clocks if n.startswith(scope+'|'+k+'[')) for k in ['held_data','dst_data','request_sync','acknowledge_sync','settle']}
 assert {k:len(v) for k,v in groups.items()}=={'held_data':7,'dst_data':7,'request_sync':3,'acknowledge_sync':3,'settle':2}
 src={clocks[n] for n in groups['held_data']};dst={clocks[n] for n in groups['dst_data']};assert len(src)==len(dst)==1 and src!=dst
 src=src.pop();dst=dst.pop()
 periods={}
 for l in (raw/'map-audit/clocks.rpt').read_text().splitlines():
  cells=[c.strip() for c in l.split(';')[1:-1]]
  if len(cells)>3:
   try:periods[cells[0]]=float(cells[2])
   except ValueError:pass
 period=periods[dst];assert 81<period<82 and 71<periods[src]<72
 resets=sorted(n for n in clocks if '|audio_mixer:audio_mixer|' in n and '|reset_release:' in n and '|release_pipe[' in n);assert len(resets)==18
 out=ROOT/'build/native-audio-r2-contract-tools';out.mkdir(exist_ok=False)
 script='''# Read-only comparison in a loaded timing netlist. No SDC export.
package require ::quartus::project
package require ::quartus::sta
project_open ap_core
set failed [catch {
 create_timing_netlist -post_map
 read_sdc
 update_timing_netlist
 file mkdir ../../audio-contract-review
 set log [open ../../audio-contract-review/scopes.txt w]
 proc checked {pattern expected} {
  set regs [get_registers $pattern]
  set names {}
  foreach_in_collection reg $regs {lappend names [get_register_info -name $reg]}
  if {[lsort $names] ne [lsort $expected]} {error "Unexpected register scope $pattern: $names"}
  return $regs
 }
'''
 def checked(var,pattern,names):
  nonlocal script
  script+=f'set {var} [checked {{{pattern}}} [list '+''.join('{'+n+'} ' for n in names)+']]\n'
 checked('held',short(scope)+'|held_data*',groups['held_data']);checked('capture',short(scope)+'|dst_data*',groups['dst_data'])
 for var,leaf in [('request','request_toggle'),('ack','acknowledge_toggle'),('req0','request_sync[0]'),('ack0','acknowledge_sync[0]')]:checked(var,short(scope)+'|'+leaf.replace('[0]','?0?'),[scope+'|'+leaf])
 script+=f'''puts $log [list AUDIO_BUNDLE_BITS [get_collection_size $held] CLOCK_AWARE_MAX_NS {4*period:.3f}]
set_false_path -from $request -to $req0
set_false_path -from $ack -to $ack0
# Clock-aware installed Lite command; NOT a pure routing bound.
set_max_delay {4*period:.3f} -from $held -to $capture
# Held through destination consumption and returned acknowledgement.
set_false_path -hold -from $held -to $capture
set audio [get_registers {{ic|audio_mixer|*}}]
set filter [get_registers {{ic|audio_mixer|audio_filters|*}}]
set status [get_registers {{ic|status?2? ic|status?3?}}]
if {{[get_collection_size $audio]==0 || [get_collection_size $filter]==0 || [get_collection_size $status]!=2}} {{error "Missing local audio/status scope"}}
set audio_clock [get_clocks {{{dst}}}]
if {{[get_collection_size $audio_clock]!=1}} {{error "Missing audio clock"}}
'''
 for variant in ['mailbox','mailbox-and-audio-reset']:
  if variant.endswith('-reset'):
   script+='set reset_pins [get_pins -hierarchical {ic|audio_mixer|*release_pipe*|clrn}]\n'
   script+='set expected_pins [list '+''.join('{'+short(n)+'|clrn} ' for n in resets)+']\n'
   script+='''set pin_names {}
foreach_in_collection pin $reset_pins {lappend pin_names [get_pin_info -name $pin]}
if {[lsort $pin_names] ne [lsort $expected_pins]} {error "Unexpected audio reset clear scope: $pin_names"}
puts $log [list AUDIO_RESET_CLEAR_PINS $pin_names]
# Intentional async clear arrivals only; release-chain D paths remain timed.
set_false_path -to $reset_pins
'''
  script+=f'''foreach model {{slow fast}} {{
 foreach temperature {{0 85}} {{
  set_operating_conditions -model $model -temperature $temperature -voltage 1100
  update_timing_netlist
  set dir ../../audio-contract-review/{variant}/$model-${{temperature}}C
  file mkdir $dir
  foreach check {{setup hold recovery removal}} {{
   report_timing -$check -npaths 10 -detail full_path -file $dir/global-$check.rpt
   report_timing -$check -to $audio -npaths 10 -detail full_path -file $dir/audio-$check.rpt
  }}
  report_timing -setup -from $held -to $capture -npaths 7 -detail full_path -file $dir/bundle-setup.rpt
  report_timing -hold -from $held -to $capture -npaths 7 -detail full_path -file $dir/bundle-hold-excluded.rpt
  foreach check {{setup hold}} {{
   report_timing -$check -from_clock $audio_clock -to_clock $audio_clock -to $audio -npaths 10 -detail full_path -file $dir/audio-local-$check.rpt
  }}
  report_timing -setup -from $status -to $filter -npaths 2 -detail full_path -file $dir/raw-status-to-filter.rpt
 }}
}}
report_sdc -file ../../audio-contract-review/{variant}/constraints.rpt
check_timing -file ../../audio-contract-review/{variant}/coverage.rpt
'''
 script+='''close $log
delete_timing_netlist
} message]
project_close -dont_export_assignments
if {$failed} {error $message}
'''
 (out/'audit-native-audio-contract.tcl').write_text(script)
 record={'state':'prepared-read-only-comparison-not-adopted','scriptSHA256':sha(out/'audit-native-audio-contract.tcl'),'toolSHA256':sha(Path(__file__)),'scope':scope,'bundleBits':7,'sourceClock':src,'destinationClock':dst,'reportedDestinationPeriodNs':period,'clockAwareMaxNs':4*period,'resetRegisters':resets,'firstStageOnlyExceptions':2,'holdOnlyBundleExceptions':1,'resetClearPinCandidates':18,'protocolProofSHA256':sha(ev/'audio-native-mailbox-a2-age-test-results.json'),'sourceManifestSHA256':sha(raw/'build/quartus-input-manifest.json'),'limits':'In-memory mapped comparison only. No file constraint adoption, fit or physical closure. Exact clear pin query may fail on name format; preserve failures and correct only the verified scope.'}
 (ev/'native-audio-r2-contract-preparation.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record,indent=2))
if __name__=='__main__':main()
