#!/usr/bin/env python3
"""Bind unchanged mailbox RTL to prior mapped nodes; emit no timing exceptions."""
import collections,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 report=ROOT/'build/diagnostic-map-v6-retrieved/analysis/register-clocks.rpt'
 groups=collections.defaultdict(dict)
 for line in report.read_text().splitlines():
  m=re.match(r'REGISTER (.*?) EDGES (.*)$',line)
  if m:
   node=m[1].strip('{}')
   if '|cdc_mailbox:' in node:
    scope,leaf=node.rsplit('|',1);groups[scope][leaf]={'node':node,'clockEdges':m[2]}
 contracts={
 'companion_catalog_metadata_link:crossing|cdc_mailbox:crossing':(83,83,'bridge','supervisor'),
 'companion_catalog_display:display|cdc_mailbox:status_mailbox':(1616,1600,'supervisor','pixel'),
 'companion_diagnostic_lifecycle:managed_lifetime.lifecycle|cdc_mailbox:commands':(1,1,'bridge','supervisor'),
 'companion_diagnostic_pad:pad|cdc_mailbox:transfer':(32,32,'bridge','supervisor'),
 'bridge_mailboxes:transfer|cdc_mailbox:command_box':(199,198,'supervisor','bridge'),
 'companion_transport_control:transport|cdc_mailbox:drain_link':(33,33,'bridge','supervisor'),
 'companion_command_mailbox:command_link|cdc_mailbox:receipt_box':(33,33,'bridge','supervisor'),
 'companion_command_mailbox:command_link|cdc_mailbox:request_box':(231,231,'supervisor','bridge'),
 'companion_payload_mailbox:result_link|cdc_mailbox:completed':(44,44,'bridge','supervisor'),
 'companion_payload_mailbox:result_link|cdc_mailbox:release_command':(32,32,'supervisor','bridge')}
 assert len(groups)==len(contracts)==10,'Changed mailbox scope'
 rows=[]
 for suffix,(width,mapped,src,dst) in contracts.items():
  matches=[s for s in groups if s.endswith(suffix)];assert len(matches)==1,suffix
  scope=matches[0];leaves=groups[scope]
  counts=collections.Counter(re.sub(r'\[.*','',n) for n in leaves)
  assert dict(counts)=={'held_data':mapped,'dst_data':mapped,'request_toggle':1,'acknowledge_toggle':1,'request_sync':3,'acknowledge_sync':3,'settle':2,'dst_valid':1},(scope,counts)
  control={name:leaves[name] for name in ['request_toggle','acknowledge_toggle','request_sync[0]','request_sync[1]','request_sync[2]','acknowledge_sync[0]','acknowledge_sync[1]','acknowledge_sync[2]']}
  # Routing proposal deliberately retains all mapped data bits, including
  # optimization differences from the source packet width.
  rows.append({'scope':scope,'sourceWidth':width,'mappedBundleBits':mapped,'sourceDomain':src,'destinationDomain':dst,
   'controlRegisters':control,'heldNodes':[v['node'] for k,v in leaves.items() if k.startswith('held_data[')],
   'captureNodes':[v['node'] for k,v in leaves.items() if k.startswith('dst_data[')],
   'proposedBundleMaxDestinationPeriods':4,'minimumProtocolCaptureDestinationPeriods':5,
   'minDelayTreatment':'Derive from actual hold-through-destination-consumption and returned acknowledgment; do not apply phase-based unrelated-clock hold relationship',
   'exceptionsPending':'Only exact toggle-to-first-sync capture candidates; internal sync stages remain ordinary; no bundle falsepath or clock-group exception'})
 cdc=ROOT/'src/fpga/core/cdc_mailbox.sv'
 assert sha(cdc)==sha(ROOT/'build/diagnostic-export-v6/project/core/cdc_mailbox.sv')
 assert sha(cdc)==sha(ROOT/'build/diagnostic-export-v7/project/core/cdc_mailbox.sv')
 record={'state':'ten-prior-mapped-mailbox-scopes-inventoried-no-SDC-adoption','sourceSHA256':{'src/fpga/core/cdc_mailbox.sv':sha(cdc),'tools/review_diagnostic_cdc_inventory.py':sha(Path(__file__))},
 'reportSHA256':sha(report),'mailboxes':rows,'totalMappedBundleBits':sum(r['mappedBundleBits'] for r in rows),
 'optimizedSourceMailbox':'bridge_mailboxes status_box is absent from V6 mapped register inventory; do not invent surviving endpoints',
 'gates':['Reconcile V7 new map and actual register clock identities','Derive fastest-corner bundle max/min bounds and uncertainty/setup margin','Review source hold/ack age and independent-reset prohibition','Narrow control first-stage/reset exceptions with endpoint guards','Physical synchronizer placement/metastability/routing and allfour corners'],
 'limits':'Prior V6 mapped graph and unchanged mailbox RTL, not the new startup V7 map. Clock edge identifiers are raw report references, not decoded clock ownership. No executable SDC, broad async groups or physical claim.'}
 dest=ROOT/'research/companion/diagnostic-target/cdc-inventory-v6-results.json';dest.write_text(json.dumps(record,indent=2)+'\n')
 print('Inventoried 10 mapped mailboxes /',record['totalMappedBundleBits'],'bundle bits; exact control/bundle nodes preserved, no constraints adopted')
if __name__=='__main__':main()
