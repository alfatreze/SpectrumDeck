#!/usr/bin/env python3
"""Verify isolated FDC map inputs/resources/clocks and available consumer audit."""
import hashlib,json,re
from pathlib import Path
from review_native_cpu_block_io import clocks,pad
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def margin(p):
 t=p.read_text();v=re.findall(r';\s*Slack\s*;\s*(-?\d+\.\d+)',t)
 if v:return min(map(float,v))
 assert '0 paths' in t or 'No paths' in t or 'no paths' in t or 'Nothing to report' in t,str(p)
 return None
def ramrows(p):
 text=(p/'src/fpga/output_files/ap_core.map.rpt').read_text();rows={}
 for line in text[text.index('; Analysis & Synthesis RAM Summary'):].splitlines():
  c=[v.strip() for v in line.split(';')[1:-1]]
  if len(c)==9 and c[3].isdigit() and c[4].isdigit() and c[7].isdigit():assert c[0] not in rows;rows[c[0]]=c[1:8]
  if rows and line.startswith('; Analysis & Synthesis DSP Block Usage Summary'):break
 assert len(rows)==29;return rows

def main():
 ev=ROOT/'research/companion/diagnostic-target';r=ROOT/'build/native-fdc-byte-r1-retrieved';b=ROOT/'build/native-audio-r2-map-retrieved'
 prep=json.loads((ev/'native-fdc-byte-r1-preparation.json').read_text());manifest=json.loads((r/'fdc-byte-evidence-manifest.json').read_text())
 for n,h in manifest.items():assert sha(r/n)==h,n
 for n,h in prep['sourceSHA256'].items():assert sha(r/n)==h,n
 for folder in ['stage-map','map-audit-worker']:
  s=json.loads((r/folder/'status.json').read_text());assert s['state']=='completed'
  for n,h in s['reportSHA256'].items():assert sha(r/n)==h,n
 old,new=clocks(b),clocks(r);common=old.keys()&new.keys();assert all(old[n]==new[n] for n in common)
 added=sorted(new.keys()-old.keys());removed=sorted(old.keys()-new.keys())
 assert added==['core_top:ic|u765:u765|i_bytes_done'] and removed==['core_top:ic|u765:u765|i_srt[0]']
 assert new[added[0]]=='ic|mp1|altera_pll_i|general[0].gpll~PLL_OUTPUT_COUNTER|divclk'
 assert sorted((r/'map-clock-review/ram-pins.txt').read_text().splitlines())==sorted((b/'map-clock-review/ram-pins.txt').read_text().splitlines())
 assert ramrows(r)==ramrows(b) and pad(r)==pad(b)
 commands=['set_false_path','set_max_delay','set_min_delay','set_multicycle_path','set_clock_groups']
 counts={cmd:sum(l.lstrip().startswith('; '+cmd+' ') for l in (r/'map-audit/constraints.rpt').read_text().splitlines()) for cmd in commands}
 assert counts=={'set_false_path':2,'set_max_delay':0,'set_min_delay':0,'set_multicycle_path':0,'set_clock_groups':0}
 coverage=(r/'map-audit/coverage.rpt').read_text()
 coverage_counts={name:int(re.search('; '+name+r'\s*;\s*(\d+)\s*;',coverage)[1]) for name in ['no_clock','multiple_clock','generated_clock','loops','latches','pll_cross_check','uncertainty','no_input_delay','no_output_delay']}
 assert all(coverage_counts[n]==0 for n in coverage_counts if n not in ['no_input_delay','no_output_delay'])
 assert coverage_counts['no_input_delay']==28 and coverage_counts['no_output_delay']==214
 resources={k:re.search('; '+k+r'\s*;\s*([^;]+);',(r/'src/fpga/output_files/ap_core.map.rpt').read_text())[1].strip() for k in ['Total registers','Total block memory bits','Total DSP Blocks','Total PLLs']}
 broad={tag:{corner:{label:{check:margin(p/f'map-audit/{corner}/{label}-{check}.rpt') for check in ['setup','hold']} for label in ['fdc','spectrum','pico','audio','integration']} for corner in ['slow-0C','slow-85C','fast-0C','fast-85C']} for tag,p in [('parent',b),('candidate',r)]}
 result={'state':'map-reviewed-target-consumer-audit-pending','resources':resources,'verifiedInputs':len(prep['sourceSHA256']),'verifiedEvidenceFiles':len(manifest),'archiveSHA256':sha(ROOT/'build/native-fdc-byte-r1-evidence.tar.gz'),'mapSeconds':json.loads((r/'stage-map/status.json').read_text())['elapsedSeconds'],'clockReview':{'commonRegisters':len(common),'changedCommonClocks':{},'addedRegisters':added,'removedRegisters':removed,'newPredicateClock':new[added[0]],'RAMPinsUnchanged':True,'RAMGroupsUnchanged':29,'PADParametersUnchanged':87,'note':'One stepping-rate logical representative absent; actual RAM pins retained. Numeric atom IDs/report ordering are not stable identities.'},'effectiveConstraintCounts':counts,'coverage':coverage_counts,'broadMargins':broad,'reviewToolSHA256':sha(Path(__file__)),'limits':'Strict unplaced map, not physical closure. Broad FDC worst paths include reset/control logic; target comparison required. No fit/assembly/deploy/production source or SDC adoption.'}
 comparison=ROOT/'build/fdc-consumer-review-retrieved'
 if comparison.exists():
  status=json.loads((comparison/'tools/status.json').read_text());assert status['state']=='completed'
  consumer={}
  for tag,case in zip(['parent','candidate'],status['cases'].values()):
   for n,h in case['reports'].items():assert sha(comparison/tag/n)==h,n
   scopes=(comparison/tag/'fdc-consumer-review/scopes.txt').read_text()
   assert re.search(r'^SCOPE done '+('0' if tag=='parent' else '1')+r'(?:\s|$)',scopes,re.M)
   consumer[tag]={}
   for corner in ['slow-0C','slow-85C','fast-0C','fast-85C']:
    consumer[tag][corner]={p.stem:margin(p) for p in (comparison/tag/'fdc-consumer-review'/corner).glob('*.rpt')}
  result.update(state='reviewed-not-selected-timeout-seek-regression',consumerMargins=consumer,consumerArchiveSHA256=sha(ROOT/'build/fdc-consumers-evidence.tar.gz'),
   decision='Preserve experiment, do not promote over audio-r2 or fit this isolated predicate. Slow0 count-to-state improves -3.535 to -2.915ns and new done-to-state is +4.176ns, but timeout-to-seek regresses +0.354 to -1.914ns. New predicate incoming reset/control setup -4.667ns remains ordinary. Review joint timeout/control/action-enable/reset cones before another structural candidate.')
 (ev/'native-fdc-byte-r1-map-review.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:result[k] for k in ['state','resources','clockReview']},indent=2))
if __name__=='__main__':main()
