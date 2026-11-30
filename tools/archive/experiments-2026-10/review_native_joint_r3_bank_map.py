#!/usr/bin/env python3
"""Hash and QoR review of the R3 bank-reuse map against measured joint-r2."""
import json, re, hashlib, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_native_cpu_block_io import clocks, pad
from review_native_fdc_byte import ramrows, margin

ROOT=Path(__file__).resolve().parents[1]
EV=ROOT/'research/companion/diagnostic-target'
RAW=ROOT/'build/native-joint-r3-bank-retrieved'
PARENT=ROOT/'build/native-joint-r2-retrieved'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    prep=json.loads((EV/'native-joint-r3-bank-preparation-20261028.json').read_text())
    gates=json.loads((EV/'native-joint-r3-bank-source-gates-20261028.json').read_text())
    assert gates['state']=='passed-source-firmware-project-constraint-identity-review-pending-map'
    assert sha(Path(prep['archive']))==prep['archiveSHA256']
    inputs=prep['sourceSHA256']; assert len(inputs)==224
    for n,h in inputs.items(): assert sha(RAW/n)==h,n
    em=json.loads((RAW/'joint-evidence-manifest.json').read_text())
    for n,h in em.items(): assert sha(RAW/n)==h,n
    for folder in ['stage-map','map-audit-worker']:
        status=json.loads((RAW/folder/'status.json').read_text())
        assert status['state']=='completed',status
        for n,h in status['reportSHA256'].items(): assert sha(RAW/n)==h,n
    log=(RAW/'stage-map/tool.log').read_text(errors='replace')
    assert 'Analysis & Synthesis was successful' in log and not re.search(r'^Error ',log,re.M)
    assert 'Ignored -post_map option' not in log
    rom=json.loads((RAW/'joint-ROM-review.json').read_text())
    assert rom['all4096WordsMatch'] and sha(RAW/rom['MIFRelativePath'])==rom['MIFSHA256']
    assert ramrows(RAW)==ramrows(PARENT)
    assert pad(RAW)==pad(PARENT)
    ram_pins=(RAW/'map-clock-review/ram-pins.txt').read_text().splitlines()
    parent_ram_pins=(PARENT/'map-clock-review/ram-pins.txt').read_text().splitlines()
    assert sorted(ram_pins)==sorted(parent_ram_pins)
    old,new=clocks(PARENT),clocks(RAW)
    common=old.keys()&new.keys()
    changed_clocks={n:[old[n],new[n]] for n in common if old[n]!=new[n]}
    assert not changed_clocks
    missing=[n for n,v in new.items() if not v]
    assert len(missing)==2 and all(n.endswith('gpll~PLL_RECONFIGFMAX_CAP_FF') for n in missing)

    constraint_text=(RAW/'map-audit/constraints.rpt').read_text()
    constraint_counts={x:sum(l.lstrip().startswith('; '+x+' ') for l in constraint_text.splitlines())
        for x in ['set_false_path','set_max_delay','set_min_delay','set_multicycle_path','set_clock_groups']}
    assert constraint_counts=={'set_false_path':2,'set_max_delay':0,'set_min_delay':0,'set_multicycle_path':0,'set_clock_groups':0}
    coverage=(RAW/'map-audit/coverage.rpt').read_text()
    coverage_counts={n:int(re.search(r'; '+n+r'\s*;\s*(\d+)\s*;',coverage)[1]) for n in
        ['no_clock','multiple_clock','generated_clock','loops','latches','pll_cross_check','uncertainty','no_input_delay','no_output_delay']}
    assert all(v==0 for n,v in coverage_counts.items() if n not in ['no_input_delay','no_output_delay'])
    assert coverage_counts['no_input_delay']==28 and coverage_counts['no_output_delay']==214

    def resource(root,label):
        text=(root/'src/fpga/output_files/ap_core.map.rpt').read_text()
        m=re.search(r'; '+re.escape(label)+r'\s*;\s*([^;]+);',text)
        assert m,label
        return int(m.group(1).replace(',','').strip())
    resources={k:resource(RAW,label) for k,label in [('registers','Total registers'),('RAMbits','Total block memory bits'),('DSPs','Total DSP Blocks'),('PLLs','Total PLLs')]}
    resources['estimatedALMs']=int(re.search(r'; Estimate of Logic utilization \(ALMs needed\)\s*;\s*([0-9,]+)',(RAW/'src/fpga/output_files/ap_core.map.rpt').read_text())[1].replace(',',''))
    parent_resources={k:resource(PARENT,label) for k,label in [('registers','Total registers'),('RAMbits','Total block memory bits'),('DSPs','Total DSP Blocks'),('PLLs','Total PLLs')]}
    parent_resources['estimatedALMs']=int(re.search(r'; Estimate of Logic utilization \(ALMs needed\)\s*;\s*([0-9,]+)',(PARENT/'src/fpga/output_files/ap_core.map.rpt').read_text())[1].replace(',',''))

    corners=['slow-0C','slow-85C','fast-0C','fast-85C']
    groups={
      'cpu-consumer-review':['f6-f0','main_flags','main_pc','main_wz','main_incdec','main_regfile','gs_all'],
      'fdc-consumer-review':['count-state','timeout-seek','sector-state','sector-seek','to-state','to-seek'],
    }
    timing={}; focus=[]; regressions=[]; hold_min=None; hold_count=0
    for corner in corners:
        timing[corner]={}
        for folder,names in groups.items():
            timing[corner][folder]={}
            for name in names:
                base=Path(folder)/corner/(name+'-setup.rpt')
                parent_margin=margin(PARENT/base); candidate_margin=margin(RAW/base)
                timing[corner][folder][name]={'jointR2':parent_margin,'candidate':candidate_margin,'deltaNs':(candidate_margin-parent_margin if parent_margin is not None and candidate_margin is not None else None)}
                if parent_margin is not None and candidate_margin is not None and candidate_margin<parent_margin-0.8:
                    regressions.append({'corner':corner,'group':folder,'path':name,'parentNs':parent_margin,'candidateNs':candidate_margin,'deltaNs':round(candidate_margin-parent_margin,3)})
                if corner in ['slow-0C','slow-85C'] and name in ['f6-f0','main_wz','main_incdec','main_regfile','count-state','timeout-seek']:
                    focus.append({'corner':corner,'group':folder,'path':name,'parentNs':parent_margin,'candidateNs':candidate_margin,'deltaNs':round(candidate_margin-parent_margin,3) if parent_margin is not None and candidate_margin is not None else None})
        for folder,names in groups.items():
            for name in names:
                p=RAW/folder/corner/(name+'-hold.rpt')
                if p.exists():
                    v=margin(p)
                    if v is not None:
                        hold_min=v if hold_min is None else min(hold_min,v);hold_count+=1
    focused_failures=[x for x in regressions if x['corner'] in ['slow-0C','slow-85C']]
    state='rejected-map-for-fit-gate'
    result={
      'state':state,'inputCount':len(inputs),'evidenceCount':len(em),'evidenceArchiveSHA256':sha(ROOT/'build/native-joint-r3-bank-evidence.tar.gz'),
      'sourceManifestSHA256':prep['sourceManifestSHA256'],'firmwareSHA256':gates['firmwareSHA256'],'mappedROM':rom,
      'mappedResources':resources,'jointR2Resources':parent_resources,'resourceDelta':{k:resources[k]-parent_resources[k] for k in resources},
      'RAMGroups':len(ramrows(RAW)),'RAMClockPins':len(ram_pins),'PADPowerupMatchesJointR2':True,
      'commonRegisterClockOwnersUnchanged':len(common),'addedClockEndpointNames':len(new.keys()-old.keys()),'removedClockEndpointNames':len(old.keys()-new.keys()),'changedClockOwners':changed_clocks,'unresolvedPLLInternalNodes':missing,
      'effectiveConstraintCounts':constraint_counts,'coverage':coverage_counts,'minimumFocusedHoldNs':hold_min,'focusedHoldReports':hold_count,
      'consumerComparisons':timing,'slowCornerRegressionsOver0p8Ns':focused_failures,
      'reasonForRejection':'The changed CPU cone improves F6→F0 setup by >0.8ns, but the new address-selected bank result regresses WZ/IncDecZ/register-file consumers by about1.8–2.2ns; despite unchanged FDC RTL, count→state and timeout→seek also regress about1.8–2.3ns from joint-r2 placement/mapping. This violates the established all-consumer 0.8ns gate; no fit launched.',
      'criticalPathObservation':'In the R3 IncDecZ report, the late RegAddrA selection feeds the bank-selected ID16 increment/decrement result and then IncDecZ. This identifies an address-selection/reduction topology issue; it does not justify a timing exception or extra capture stage.',
      'limits':'Map and all five audits completed; this is not fitted timing closure, physical packing/PLL/CDC/reset/I/O/device qualification. Candidate rejected for fit, no assembly/deploy.',
      'reviewerSHA256':sha(Path(__file__)),
    }
    out=EV/'native-joint-r3-bank-map-rejected-20261028.json'
    out.write_text(json.dumps(result,indent=2)+'\n')
    (RAW/'map-review.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'state':state,'resourceDelta':result['resourceDelta'],'slowCornerRegressionsOver0p8Ns':focused_failures,'fitEligible':False},indent=2))

if __name__=='__main__': main()
