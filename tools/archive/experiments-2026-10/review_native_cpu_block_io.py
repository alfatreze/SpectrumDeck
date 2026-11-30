#!/usr/bin/env python3
"""Verify CPU map evidence and compare clocks/resources with audio-r2 baseline."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def clocks(p):
 d={}
 for l in (p/'map-clock-review/register-clock-sources.txt').read_text().splitlines():
  if l.startswith('REGISTER_CLOCK '):
   _,n,c=l.split(maxsplit=2);n=n.strip('{}');assert n not in d;d[n]=c.strip('{}')
 return d
def pad(p):
 d={}
 for b in re.split(r'(?=^ATOM )',(p/'map-pad-powerup-review/parameters.txt').read_text(),flags=re.M)[1:]:
  n=re.search(r'NAME \{([^}]+)\} TYPE FF',b)[1]
  d[n]=sorted(l for l in b.splitlines() if l.startswith('PARAM '))
  assert 'PARAM BOOL_POWERS_UP 0' in d[n] and 'PARAM BOOL_POWER_UP_DONT_CARE 0' in d[n]
 assert len(d)==87
 return d
def main():
 ev=ROOT/'research/companion/diagnostic-target';r=ROOT/'build/native-cpu-block-io-r1-retrieved';b=ROOT/'build/native-audio-r2-map-retrieved'
 prep=json.loads((ev/'native-cpu-block-io-r1-preparation.json').read_text())
 manifest=json.loads((r/'cpu-block-io-evidence-manifest.json').read_text())
 for n,h in manifest.items():assert sha(r/n)==h,n
 for n,h in prep['sourceSHA256'].items():assert sha(r/n)==h,n
 for folder in ['stage-map','map-audit-worker']:
  s=json.loads((r/folder/'status.json').read_text());assert s['state']=='completed'
  for n,h in s['reportSHA256'].items():assert sha(r/n)==h,n
 old,new=clocks(b),clocks(r);common=old.keys()&new.keys();changed={n:[old[n],new[n]] for n in common if old[n]!=new[n]};assert not changed
 assert sorted((r/'map-clock-review/ram-pins.txt').read_text().splitlines())==sorted((b/'map-clock-review/ram-pins.txt').read_text().splitlines())
 assert pad(r)==pad(b)
 counts={cmd:sum(l.lstrip().startswith('; '+cmd+' ') for l in (r/'map-audit/constraints.rpt').read_text().splitlines()) for cmd in ['set_false_path','set_max_delay','set_min_delay','set_multicycle_path','set_clock_groups']}
 assert counts=={'set_false_path':2,'set_max_delay':0,'set_min_delay':0,'set_multicycle_path':0,'set_clock_groups':0}
 resources={k:re.search('; '+k+r'\s*;\s*([^;]+);',(r/'src/fpga/output_files/ap_core.map.rpt').read_text())[1].strip() for k in ['Total registers','Total block memory bits','Total DSP Blocks','Total PLLs']}
 margins={}
 for label,p in [('parent',b),('candidate',r)]:
  margins[label]={}
  for corner in ['slow-0C','slow-85C','fast-0C','fast-85C']:
   margins[label][corner]={}
   for check in ['setup','hold']:
    t=(p/f'map-audit/{corner}/spectrum-{check}.rpt').read_text()
    margins[label][corner][check]=min(map(float,re.findall(r';\s*Slack\s*;\s*(-?\d+\.\d+)',t)))
 removed=sorted(old.keys()-new.keys());assert removed==['core_top:ic|u765:u765|i_srt[0]']
 result={'state':'map-complete-consumer-comparison-pending','archiveSHA256':sha(ROOT/'build/native-cpu-block-io-r1-evidence.tar.gz'),'verifiedEvidenceFiles':len(manifest),'verifiedInputs':len(prep['sourceSHA256']),'mapSeconds':json.loads((r/'stage-map/status.json').read_text())['elapsedSeconds'],'resources':resources,'clockReview':{'logicalRegisters':len(new),'commonRegisters':len(common),'changedCommonClocks':changed,'addedRegisters':sorted(new.keys()-old.keys()),'removedRegisters':removed,'removedRegisterNote':'One stepping-rate logical representative is absent; FDC source unchanged. This does not imply a missing RAM clock. All actual RAM clock pins and common register clocks retained.','exactRAMPinsUnchanged':True,'PADParametersUnchanged':True,'comparisonNote':'RAM pin ordering and PAD numeric atom IDs can change; compare canonical pin/name/parameter records.'},'effectiveConstraintCounts':counts,'mainCPUMargins':margins,'limits':'Unplaced strict map only. Broad main-CPU worst setup worsens; no selection until target and combined consumer comparison. No new fit, assembly, deploy or source CPU adoption.'}
 comparison=ROOT/'build/cpu-consumer-review-retrieved'
 status=json.loads((comparison/'tools/status.json').read_text());assert status['state']=='completed'
 for tag,case in zip(['parent','candidate'],status['cases'].values()):
  for n,h in case['reports'].items():assert sha(comparison/tag/n)==h,n
 consumer={}
 for tag in ['parent','candidate']:
  consumer[tag]={}
  scopes=(comparison/tag/'cpu-consumer-review/scopes.txt').read_text()
  for label,count in [('main_flags',16),('main_pc',16),('main_wz',16),('main_incdec',1),('main_regfile',128),('gs_all',361),('main_f0',1),('main_f6',1)]:
   assert re.search(r'^SCOPE '+label+' '+str(count)+r' ',scopes,re.M),(tag,label)
  for corner in ['slow-0C','slow-85C','fast-0C','fast-85C']:
   consumer[tag][corner]={}
   for label in ['f6-f0','main_flags','main_pc','main_wz','main_incdec','main_regfile','gs_all']:
    consumer[tag][corner][label]={}
    for check in ['setup','hold']:
     text=(comparison/tag/f'cpu-consumer-review/{corner}/{label}-{check}.rpt').read_text()
     values=re.findall(r';\s*Slack\s*;\s*(-?\d+\.\d+)',text);assert values,(tag,corner,label,check)
     consumer[tag][corner][label][check]=min(map(float,values))
 result.update(state='reviewed-not-selected-combined-consumer-regression',consumerMargins=consumer,
  consumerArchiveSHA256=sha(ROOT/'build/cpu-consumers-evidence.tar.gz'),
  decision='Preserve experiment; do not promote over audio-r2. Target F6-to-F0 improves 0.596/0.636ns in slow mapped corners but remains negative; PC/WZ/IncDecZ/register-file and GS worst setup worsen. No further arithmetic-only variants without whole decode/register-select cone evidence.',
  limits='Strict unplaced mapped comparison, not physical timing. No production CPU/SDC change, new fit, assembly or deployment. Main flags scope includes F and alternate Fp; GS scope includes all CPU registers.')
 (ev/'native-cpu-block-io-r1-map-review.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:result[k] for k in ['state','resources','clockReview']},indent=2))
if __name__=='__main__':main()
