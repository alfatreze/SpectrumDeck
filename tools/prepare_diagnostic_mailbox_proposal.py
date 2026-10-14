#!/usr/bin/env python3
"""Prepare a guarded, in-memory-only V8 mailbox STA experiment.

Lite25.1 set_max/min_delay retain clock latencies and have no datapath_only
option. This experiment must not be described as a pure routing bound.
"""
import collections,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target';raw=ROOT/'build/diagnostic-map-v8-retrieved'
 inventory=evidence/'cdc-inventory-v6-results.json';prior=json.loads(inventory.read_text())
 mapped=json.loads((evidence/'map-review-v8.json').read_text());periods={r[0]:float(r[2]) for r in mapped['clockRows']}
 clocks={}
 for line in (raw/'clock-review/register-clock-sources.txt').read_text().splitlines():
  m=re.fullmatch(r'REGISTER_CLOCK (.*?) (.*)',line)
  if m:clocks[m[1].strip('{}')]=m[2].strip('{}')
 assert sha(ROOT/'src/fpga/core/cdc_mailbox.sv')==prior['sourceSHA256']['src/fpga/core/cdc_mailbox.sv']
 grouped=collections.defaultdict(dict)
 for line in (raw/'analysis/register-clocks.rpt').read_text().splitlines():
  m=re.match(r'REGISTER (.*?) EDGES ',line)
  if m and '|cdc_mailbox:' in m[1]:
   scope,leaf=m[1].strip('{}').rsplit('|',1);grouped[scope][leaf]=scope+'|'+leaf
 assert len(grouped)==len(prior['mailboxes'])==10
 rows=[]
 for old in prior['mailboxes']:
  scope=old['scope'];nodes=grouped[scope]
  counts=collections.Counter(re.sub(r'\[.*','',k) for k in nodes)
  assert counts=={'held_data':old['mappedBundleBits'],'dst_data':old['mappedBundleBits'],'request_sync':3,'acknowledge_sync':3,'request_toggle':1,'acknowledge_toggle':1,'settle':2,'dst_valid':1},(scope,counts)
  src={clocks[n] for k,n in nodes.items() if k.startswith('held_data[')};dst={clocks[n] for k,n in nodes.items() if k.startswith('dst_data[')}
  assert len(src)==len(dst)==1
  source=src.pop();destination=dst.pop();assert destination in periods
  assert clocks[nodes['request_toggle']]==source and clocks[nodes['request_sync[0]']]==destination
  assert clocks[nodes['acknowledge_toggle']]==destination and clocks[nodes['acknowledge_sync[0]']]==source
  rows.append({'scope':scope,'bits':old['mappedBundleBits'],'sourceClock':source,'destinationClock':destination,'destinationPeriodNs':periods[destination],'clockAwareMaxNs':round(4*periods[destination],3)})
 out=ROOT/'build/diagnostic-mailbox-proposal';out.mkdir(exist_ok=False)
 script='''# Diagnostic in-memory experiment only; no frozen SDC adoption.
package require ::quartus::project
package require ::quartus::sta
project_open diagnostic
create_timing_netlist -post_map
read_sdc
update_timing_netlist
file mkdir ../mailbox-proposal
set scopes [open ../mailbox-proposal/scopes.txt w]
proc checked {pattern expected exact} {
 set regs [get_registers $pattern]
 if {[get_collection_size $regs] != $expected} {error "Changed mailbox scope $pattern"}
 if {$exact ne ""} {
  foreach_in_collection r $regs {
   if {[get_register_info -name $r] ne $exact} {error "Wrong mailbox node $pattern"}
  }
 }
 return $regs
}
'''
 for i,row in enumerate(rows):
  scope=row['scope'];script+=f'\nset scope {{{scope}}}\n'
  script+=f'set held [checked "${{scope}}|held_data*" {row["bits"]} ""]\nset capture [checked "${{scope}}|dst_data*" {row["bits"]} ""]\n'
  for var,leaf in [('request','request_toggle'),('ack','acknowledge_toggle'),('req0','request_sync[0]'),('ack0','acknowledge_sync[0]')]:
   pattern=leaf.replace('[0]','?0?');script+=f'set {var} [checked "${{scope}}|{pattern}" 1 {{{scope}|{leaf}}}]\n'
  script+=f'''puts $scopes [list SCOPE $scope BITS {row['bits']} MAX_NS {row['clockAwareMaxNs']:.3f} MIN_NS 0]
# Only asynchronous toggle arrivals at exact first stages are excluded.
set_false_path -from $request -to $req0
set_false_path -from $ack -to $ack0
# Supported clock-aware constraints, NOT -datapath_only; inspect latencies.
set_max_delay {row['clockAwareMaxNs']:.3f} -from $held -to $capture
set_min_delay 0.000 -from $held -to $capture
report_timing -setup -from $held -to $capture -npaths 5 -detail full_path -file ../mailbox-proposal/bundle-{i}-setup.rpt
report_timing -hold -from $held -to $capture -npaths 5 -detail full_path -file ../mailbox-proposal/bundle-{i}-hold.rpt
'''
 script+='''close $scopes
foreach check {setup hold recovery removal} {
 report_timing -$check -npaths 25 -detail full_path -file ../mailbox-proposal/global-$check.rpt
}
report_sdc -file ../mailbox-proposal/constraints.rpt
check_timing -file ../mailbox-proposal/coverage.rpt
delete_timing_netlist
project_close -dont_export_assignments
'''
 (out/'audit-mailboxes.tcl').write_text(script)
 record={'state':'prepared-diagnostic-clock-aware-proposal-not-adopted','mailboxes':rows,'firstStageOnlyFalsePaths':20,'mappedBundleBits':sum(r['bits'] for r in rows),'scriptSHA256':sha(out/'audit-mailboxes.tcl'),
 'sourceSHA256':{'tools/prepare_diagnostic_mailbox_proposal.py':sha(Path(__file__))},'priorInventorySHA256':sha(inventory),
 'limits':'Exact V8 mapped nodes/clocks and unchanged mailbox RTL. Clock-aware max/min retain clock network latencies; not pure routing bounds. Need effective latency/uncertainty/hold review and physical corners before adoption. No reset/PLL/I/O/CPU exceptions.'}
 (evidence/'mailbox-proposal-preparation.json').write_text(json.dumps(record,indent=2)+'\n');print('Prepared10mailbox clock-aware bounds/20exact control first stages, no frozen constraints changed')
if __name__=='__main__':main()
