#!/usr/bin/env python3
"""Joint immutable r14 grouped-priority one-hot map review for an isolated physical measurement map.

Mapped estimates characterize risk; this never accepts timing, assembles,
deploys, or hides ordinary/CDC/reset/I/O failures.
"""
import argparse,json,re,hashlib,fnmatch
from pathlib import Path
from collections import Counter
from review_native_cpu_block_io import clocks,pad
from review_native_fdc_byte import ramrows,margin
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);a=p.parse_args();r=a.raw.resolve();ev=ROOT/'research/companion/diagnostic-target'
 prep=json.loads((ev/'native-cpu-bank-grouped-r14-preparation.json').read_text());parent=ROOT/'build/native-joint-r2-retrieved'
 assert sha(r/'build/quartus-input-manifest.json')==prep['sourceManifestSHA256']
 for n,h in prep['sourceSHA256'].items():assert sha(r/n)==h,n
 evidence=json.loads((r/'joint-evidence-manifest.json').read_text())
 for n,h in evidence.items():assert sha(r/n)==h,n
 for folder in ['stage-map','map-audit-worker']:
  status=json.loads((r/folder/'status.json').read_text());assert status['state']=='completed'
  for n,h in status['reportSHA256'].items():assert sha(r/n)==h,n
 assert not any('Ignored -post_map option' in p.read_text(errors='replace') for p in (r/'map-audit-worker').glob('*.log'))
 log=(r/'stage-map/tool.log').read_text();assert 'Analysis & Synthesis was successful' in log and not re.search(r'^Error ',log,re.M)
 assert not re.search(r'Ignored assignment.*(?:keep|POWER_UP)',log,re.I)
 rom=json.loads((r/'joint-ROM-review.json').read_text());assert rom['all4096WordsMatch'] and sha(r/rom['MIFRelativePath'])==rom['MIFSHA256']
 assert ramrows(r)==ramrows(parent) and pad(r)==pad(parent)
 assert sorted((r/'map-clock-review/ram-pins.txt').read_text().splitlines())==sorted((parent/'map-clock-review/ram-pins.txt').read_text().splitlines())
 old,new=clocks(parent),clocks(r);common=old.keys()&new.keys();assert all(old[n]==new[n] for n in common)
 missing=[n for n,c in new.items() if not c];assert len(missing)==2 and all(n.endswith('gpll~PLL_RECONFIGFMAX_CAP_FF') for n in missing)
 assert not [n for n in new if '|u765:u765|i_seek_plus_' in n or any(x in n for x in ['IDReadSelect','ID16Value','sd_read_take','sd_read_cond','bank_inc','bank_dec','inc_hi','dec_hi','base_hi','inc_lo','dec_lo','base_lo'])],'Combinational keep boundary unexpectedly retained as FF'
 fast='ic|mp1|altera_pll_i|general[0].gpll~PLL_OUTPUT_COUNTER|divclk'
 new_fdc={n:c for n,c in new.items() if '|u765:u765|' in n and any(t in n for t in ['i_bytes_done','i_timeout_done','i_sector_live','i_weak_multiplier'])}
 expected_fdc={'core_top:ic|u765:u765|'+name for name in ['i_bytes_done','i_timeout_done','i_sector_live']} | {f'core_top:ic|u765:u765|i_weak_multiplier[{bit}]' for bit in range(3)}
 assert set(new_fdc)==expected_fdc and all(c==fast for c in new_fdc.values()),new_fdc
 ancestor=ROOT/'build/native-audio-r2-map-retrieved'
 ancestor_manifest=json.loads((ancestor/'audio-r2-archive-manifest.json').read_text())
 assert sha(ancestor/'map-clock-review/register-clock-sources.txt')==ancestor_manifest['evidenceSHA256']['map-clock-review/register-clock-sources.txt']
 ancestor_clocks=clocks(ancestor);restored={}
 for n in new.keys()-old.keys():
  if '|u765:u765|' not in n and '|T80pa:cpu|' not in n:
   assert n=='io_bridge_peripheral:ibs|phy_spimosi~en' and n in ancestor_clocks and new[n]==ancestor_clocks[n],n
   restored[n]=new[n]
 constraints=(r/'map-audit/constraints.rpt').read_text();counts={c:sum(l.lstrip().startswith('; '+c+' ') for l in constraints.splitlines()) for c in ['set_false_path','set_max_delay','set_min_delay','set_multicycle_path','set_clock_groups']}
 assert counts=={'set_false_path':2,'set_max_delay':0,'set_min_delay':0,'set_multicycle_path':0,'set_clock_groups':0}
 vendor=[l for l in constraints.splitlines() if l.lstrip().startswith('; set_false_path ')]
 expected_vendor=[('*rdptr_g*',r'\*ws_dgrp\|dffpipe_[a-z0-9]+:dffpipe[0-9]+\|dffe[0-9]+a\*'),('*delayed_wrptr_g*',r'\*rs_dgwp\|dffpipe_[a-z0-9]+:dffpipe[0-9]+\|dffe[0-9]+a\*')]
 # Quartus generated generic-instance suffixes vary with elaboration order.
 # Validate actual patterns, matched scope and clock ownership, not stale IDs.
 for line,(source,target_regex) in zip(vendor,expected_vendor):
  patterns=re.findall(r'\[get_keepers \{([^}]+)\}\]',line)
  assert 'HDL-embedded SDC_STATEMENT' in line and len(patterns)==2 and patterns[0]==source and re.fullmatch(target_regex,patterns[1]),line
  target=patterns[1]
  nodes=[n for n in new if fnmatch.fnmatchcase(n,source) or fnmatch.fnmatchcase(n,target)]
  assert nodes and all('|audio_mixer:audio_mixer|sync_fifo:sync_fifo|dcfifo:dcfifo_component|' in n for n in nodes)
 coverage=(r/'map-audit/coverage.rpt').read_text();gaps={n:int(re.search('; '+n+r'\s*;\s*(\d+)\s*;',coverage)[1]) for n in ['no_clock','multiple_clock','generated_clock','loops','latches','pll_cross_check','uncertainty','no_input_delay','no_output_delay']}
 assert all(v==0 for n,v in gaps.items() if n not in ['no_input_delay','no_output_delay']) and gaps['no_input_delay']==28 and gaps['no_output_delay']==214
 resources={k:re.search('; '+k+r'\s*;\s*([^;]+);',(r/'src/fpga/output_files/ap_core.map.rpt').read_text())[1].strip() for k in ['Total registers','Total block memory bits','Total DSP Blocks','Total PLLs','Combinational ALUT usage for logic']}
 assert resources['Total block memory bits']=='1,314,656' and resources['Total DSP Blocks']=='14' and resources['Total PLLs']=='2'
 assert int(resources['Total registers'].replace(',',''))<17500
 assert int(resources['Combinational ALUT usage for logic'].replace(',',''))<=25528,'More than2000extra combinationalALUTs vsjoint-r2'
 consumer={};comparisons={}
 for corner in ['slow-0C','slow-85C','fast-0C','fast-85C']:
  consumer[corner]={}
  for folder in ['cpu-consumer-review','fdc-consumer-review']:
   consumer[corner][folder]={q.stem:margin(q) for q in (r/folder/corner).glob('*.rpt')}
  comparisons[corner]={}
  for label,oldfile,newfile in [
   ('CPU-F6-F0',ROOT/'build/cpu-consumer-review-retrieved/parent'/f'cpu-consumer-review/{corner}/f6-f0-setup.rpt',r/f'cpu-consumer-review/{corner}/f6-f0-setup.rpt'),
   ('CPU-IncDecZ',ROOT/'build/cpu-consumer-review-retrieved/parent'/f'cpu-consumer-review/{corner}/main_incdec-setup.rpt',r/f'cpu-consumer-review/{corner}/main_incdec-setup.rpt'),
   ('FDC-timeout-seek',ROOT/'build/fdc-consumer-review-retrieved/parent'/f'fdc-consumer-review/{corner}/timeout-seek-setup.rpt',r/f'fdc-consumer-review/{corner}/timeout-seek-setup.rpt'),
   ('FDC-count-state',ROOT/'build/fdc-consumer-review-retrieved/parent'/f'fdc-consumer-review/{corner}/count-state-setup.rpt',r/f'fdc-consumer-review/{corner}/count-state-setup.rpt')]:comparisons[corner][label]={'parent':margin(oldfile),'candidate':margin(newfile)}
 # Compare against the selected joint-r2 source, including its focused F2 reference.
 parent_cpu=parent/'cpu-consumer-review'
 parent_evidence=json.loads((parent/'joint-evidence-manifest.json').read_text())
 for n,h in parent_evidence.items():assert sha(parent/n)==h,n
 differences={};failures=[]
 for corner in ['slow-0C','slow-85C','fast-0C','fast-85C']:
  differences[corner]={}
  for group in ['main_flags','main_pc','main_wz','main_incdec','main_regfile','gs_all','f6-f0']:
   before=margin(parent_cpu/corner/(group+'-setup.rpt'));after=consumer[corner]['cpu-consumer-review'][group+'-setup']
   differences[corner][group]={'parent':before,'candidate':after}
   if corner.startswith('slow'):
    if after is not None and after<before-0.8:failures.append({'corner':corner,'group':group,'parent':before,'candidate':after,'gate':'maximum0.8ns regression'})
  weak_margins={}
  for label in ['count-weak-predicate','sector-weak-predicate','weak-predicate-state']:
   for check in ['setup','hold']:
    value=margin(r/f'fdc-consumer-review/{corner}/{label}-{check}.rpt')
    weak_margins[label+'-'+check]=value
    if value is None or (corner.startswith('slow') and check=='setup' and value<0) or (check=='hold' and value<0):
     failures.append({'corner':corner,'group':label+'-'+check,'candidate':value,'gate':'nonnegative new weak-predicate path'})
  comparisons.setdefault(corner,{})['weakPredicateMargins']=weak_margins
  for group in ['count-state','timeout-seek','sector-state','done-state','count-seek','sector-seek']:
   before=margin(parent/'fdc-consumer-review'/corner/(group+'-setup.rpt'));after=consumer[corner]['fdc-consumer-review'][group+'-setup']
   differences[corner]['FDC-'+group]={'parent':before,'candidate':after}
   if corner.startswith('slow') and after is not None and after<before-0.8:failures.append({'corner':corner,'group':'FDC-'+group,'parent':before,'candidate':after,'gate':'maximum0.8ns regression'})
  if corner.startswith('slow'):
   c=differences[corner]['main_regfile']
   if c['candidate'] is None or c['candidate']<c['parent']+0.8:failures.append({'corner':corner,'group':'main_regfile','parent':c['parent'],'candidate':c['candidate'],'gate':'minimum0.8ns gain'})
  for folder in ['cpu-consumer-review','fdc-consumer-review']:
   for label,value in consumer[corner][folder].items():
    if label.endswith('-hold') and value is not None and value<0:failures.append({'corner':corner,'group':label,'candidate':value,'gate':'nonnegative focused hold'})
 if failures:
  rejected={'state':'rejected-no-fit','failures':failures,'consumerMargins':consumer,'selectedParentComparisons':differences,'mappedResources':resources,'inputCount':len(prep['sourceSHA256']),'sourceManifestSHA256':prep['sourceManifestSHA256'],'verifiedEvidenceFiles':len(evidence),'mappedROM':rom,'toolSHA256':sha(Path(__file__)),'limits':'Complete mapped timing comparison, not physical closure. No fit/assembly/deployment.'}
  (ev/'native-cpu-bank-grouped-r14-map-rejected.json').write_text(json.dumps(rejected,indent=2)+'\n')
  (r/'map-review.json').write_text(json.dumps(rejected,indent=2)+'\n')
  print(json.dumps(rejected,indent=2));raise RuntimeError('Preset timing gates failed; no fit')
 result={'state':'reviewed-for-measurement-fit-not-timing-acceptance','inputCount':len(prep['sourceSHA256']),'sourceManifestSHA256':prep['sourceManifestSHA256'],'mappedROM':rom,'mappedResources':resources,'coverage':gaps,'effectiveConstraintCounts':counts,'RAMClockPins':926,'RAMGroups':29,'commonRegisterClocksUnchanged':len(common),'addedRegisters':sorted(new.keys()-old.keys()),'restoredAncestorClockRepresentatives':restored,'removedRegisters':sorted(old.keys()-new.keys()),'newFDCStateClocks':new_fdc,'unresolvedPLLInternalNodes':missing,'consumerMargins':consumer,'targetComparisons':comparisons,'selectedParentComparisons':differences,'toolSHA256':sha(Path(__file__)),'authorization':'User explicitly requested continuation through fit start; isolated full-core diagnostic measurement only.','runtimeReference':'Latest measured full-core fit2h33m42; prior3h04m39 and range1h27m35–4h41m plus audits/placement variation.','limits':'Measurement only, finite protocol exerciser retains guest hold. Negative ordinary/CDC/reset/I/O paths remain visible and prohibit release/closure. No assembly or deployment. All fitted corners, RAM packing, PLL realization, constraint coverage and physical CDC/reset/hold/I/O review required afterward.'}
 (ev/'native-cpu-bank-grouped-r14-map-review.json').write_text(json.dumps(result,indent=2)+'\n');(r/'map-review.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'state':result['state'],'resources':resources,'selectedParentComparisons':differences},indent=2))
if __name__=='__main__':main()
