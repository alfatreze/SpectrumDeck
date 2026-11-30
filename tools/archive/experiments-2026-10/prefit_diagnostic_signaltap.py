#!/usr/bin/env python3
"""Review the isolated measurement map/SDC, then optionally launch one fit."""
import argparse,hashlib,json,re,shutil,subprocess,time
from pathlib import Path

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--launch-fit',action='store_true');a=p.parse_args();r=a.root.resolve()
 while True:
  status=json.loads((r/'stage-map/status.json').read_text())
  if status['state']!='running':break
  time.sleep(10)
 log=(r/'stage-map/tool.log').read_text()
 assert 'Analysis & Synthesis was successful' in log,'Map did not succeed'
 original=json.loads((r/'inputs.json').read_text());derived={'db/diagnostic.db_info','db/diagnostic.sld_design_entry.sci'}
 changed={n for n,h in original.items() if not (r/'project'/n).is_file() or sha(r/'project'/n)!=h}
 assert changed<=derived,changed
 if status['state']!='completed':
  assert status['state']=='failed' and 'Frozen drift: db/' in status.get('error',''),status
 inputs={n:h for n,h in original.items() if n not in derived}
 assert len(inputs)==60 and 'db/spi_capture_auto_stripped.stp' in inputs
 shutil.copyfile(r/'inputs.json',r/'inputs-map-launch.json')
 (r/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
 def verify():
  for n,h in inputs.items():assert sha(r/'project'/n)==h,n
 verify()
 q=(r/'project/diagnostic.qsf').read_text()
 for field in ['SLD_DATA_BITS=104','SLD_TRIGGER_BITS=104','SLD_SAMPLE_DEPTH=4096']:
  assert field in q,field
 assert 'CONNECT_TO_SLD_NODE_ENTITY_PORT acq_clk -to clk_74a -section_id spi_capture' in q
 connections={kind:[] for kind in ['acq_data_in','acq_trigger_in']}
 for line in q.splitlines():
  m=re.search(r'CONNECT_TO_SLD_NODE_ENTITY_PORT (acq_data_in|acq_trigger_in)\[(\d+)\] -to (.*?) -section_id spi_capture$',line)
  if m:connections[m[1]].append((int(m[2]),m[3].strip('"')))
 import xml.etree.ElementTree as E
 session=E.parse(r/'project/diagnostic/spi_capture.stp').getroot()
 expected=[x.attrib['name'] for x in session.findall('instance/signal_set/signal_vec/data_input_vec/wire')]
 assert len(expected)==104
 for pairs in connections.values():assert pairs==list(enumerate(expected)),pairs
 stage=r/'map-sdc-review';stage.mkdir()
 start=time.monotonic()
 with (stage/'tool.log').open('w') as f:
  subprocess.run(['/home/taualpha/intelFPGA_lite/25.1std/quartus/bin/quartus_sta','-t','../audit-map-sdc.tcl'],cwd=r/'project',stdout=f,stderr=subprocess.STDOUT,check=True)
 verify()
 constraints=(stage/'constraints.rpt').read_text()
 counts={cmd:sum(line.lstrip().startswith('; '+cmd+' ') for line in constraints.splitlines()) for cmd in ['set_false_path','set_max_delay','set_multicycle_path']}
 assert counts=={'set_false_path':29,'set_max_delay':9,'set_multicycle_path':2},counts
 clocks=(stage/'clocks.rpt').read_text();assert '71.431' in clocks and '81.359' in clocks
 assert 'Ignored assignment POWER_UP' not in log
 rpt=(r/'project/output_files/diagnostic.map.rpt').read_text()
 # QSF intent is insufficient: synthesis may remove/recode a requested source.
 connection_rows=[]
 for line in rpt.splitlines():
  cells=[cell.strip() for cell in line.split(';')]
  if len(cells)>=8 and cells[2]=='pre-synthesis' and cells[3] in ['connected','missing','inaccessible','illegal']:
   connection_rows.append(cells)
 assert len(connection_rows)==209,('Changed probe table',len(connection_rows))
 assert all(cells[3]=='connected' for cells in connection_rows),[(cells[1],cells[3]) for cells in connection_rows if cells[3]!='connected']
 resources={}
 for key in ['Total registers','Total block memory bits','Total DSP Blocks','Total PLLs']:
  m=re.search(r'; '+re.escape(key)+r'\s*;\s*([^;]+);',rpt);assert m,key;resources[key]=m[1].strip()
 assert 274432 <= int(resources['Total block memory bits'].replace(',','')) <= 1048576 and resources['Total PLLs']=='2',resources
 record={'state':'reviewed-for-measurement-fit-not-timing-acceptance','mappedResources':resources,'conservativeMappedMemoryBudgetBits':1048576,
 'vendorRequestedDataNodes':104,'vendorRequestedTriggerNodes':104,'acquisitionClock':'clk_74a','sampleDepth':4096,
 'rawSampleBitsRequested':104*4096,'effectiveConstraintCounts':counts,'inputCount':len(inputs),
 'inputManifestSHA256':sha(r/'inputs.json'),'mapLaunchManifestSHA256':sha(r/'inputs-map-launch.json'),
 'derivedMetadataDriftReviewed':sorted(changed),'excludedDerivedMetadata':sorted(derived),
 'sdcReviewSeconds':round(time.monotonic()-start,2),'toolSHA256':sha(Path(__file__)),
 'runtimeReferenceReported':'Full-core latest1h38m06s, older1h27m35s–4h41m; instrumented diagnostic fit runtime unknown.',
 'authorization':'User expressly authorized SignalTap fit/build for measurement with unresolved SPI/electrical contract; not programming.',
 'limits':'Vendor post-fit SignalTap insertion still must resolve every probe and fit its memory. No proof of physical sampling/electrical/ordinary/acquisition timing until fitted review; no automatic assembly or deployment.'}
 (r/'map-review.json').write_text(json.dumps(record,indent=2)+'\n')
 print(json.dumps(record),flush=True)
 if a.launch_fit:
  with (r/'fit-worker.log').open('x') as f:
   child=subprocess.Popen(['python3',str(r/'run_diagnostic_signaltap_stage.py'),'--root',str(r),'--stage','fit'],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
  (r/'fit-launch.json').write_text(json.dumps({'pid':child.pid,'root':str(r),'state':'launched-after-source-SDC-review'},indent=2)+'\n')
if __name__=='__main__':main()
