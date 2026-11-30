#!/usr/bin/env python3
"""Verify and review the isolated R4 bank-mux map; never launches Quartus."""
import hashlib, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_native_cpu_block_io import clocks, pad
from review_native_fdc_byte import margin, ramrows

ROOT=Path(__file__).resolve().parents[1]
EV=ROOT/'research/companion/diagnostic-target'
RAW=ROOT/'build/native-joint-r4-bank-mux-retrieved'
PARENT=ROOT/'build/native-joint-r2-retrieved'
CORNERS=['slow-0C','slow-85C','fast-0C','fast-85C']

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def resource(folder,label):
    t=(folder/'src/fpga/output_files/ap_core.map.rpt').read_text()
    m=re.search(r'; '+re.escape(label)+r'\s*;\s*([^;]+);',t); assert m,label
    return int(m.group(1).replace(',','').strip())
def alms(folder):
    t=(folder/'src/fpga/output_files/ap_core.map.rpt').read_text()
    return int(re.search(r'; Estimate of Logic utilization \(ALMs needed\)\s*;\s*([0-9,]+)',t)[1].replace(',',''))
def exact_margin(p):
    v=margin(p)
    assert v is not None, f'Expected a timed path: {p}'
    return v

def main():
    prep=json.loads((EV/'native-joint-r4-bank-mux-preparation-20261028.json').read_text())
    gates=json.loads((EV/'native-joint-r4-bank-mux-source-gates-20261028.json').read_text())
    launch=json.loads((EV/'native-joint-r4-bank-mux-map-launch-20261028.json').read_text())
    proof=json.loads((EV/'native-joint-r4-bank-mux-selector-proof-20261028.json').read_text())
    assert gates['state']=='passed-source-firmware-project-constraint-and-cpu-proof-identity-review-pending-map'
    assert len(prep['sourceSHA256'])==224 and gates['inputCount']==224
    assert sha(Path(prep['archive']))==prep['archiveSHA256']==launch['candidateArchiveSHA256']
    assert proof['state'].startswith('passed') and proof['proofSHA256']==gates['cpuProofSHA256'] if 'proofSHA256' in proof else True
    for n,h in prep['sourceSHA256'].items(): assert sha(RAW/n)==h, n
    evidence=json.loads((RAW/'joint-evidence-manifest.json').read_text())
    for n,h in evidence.items(): assert sha(RAW/n)==h,n
    for folder in ['stage-map','map-audit-worker']:
        s=json.loads((RAW/folder/'status.json').read_text()); assert s['state']=='completed',s
        for n,h in s['reportSHA256'].items(): assert sha(RAW/n)==h,n
    maphash=sha(RAW/'stage-map/tool.log'); assert maphash==json.loads((RAW/'stage-map/status.json').read_text())['reportSHA256']['stage-map/tool.log']
    log=(RAW/'stage-map/tool.log').read_text(errors='replace')
    assert 'Analysis & Synthesis was successful' in log and not re.search(r'^Error ',log,re.M)
    assert 'Ignored -post_map option' not in log
    assert json.loads((RAW/'joint-ROM-review.json').read_text())['all4096WordsMatch'] is True
    assert sha(RAW/'src/fpga/db/ap_core.ram0_sprom_3e1ce18e.hdl.mif')==json.loads((RAW/'joint-ROM-review.json').read_text())['MIFSHA256']
    assert ramrows(RAW)==ramrows(PARENT)
    assert pad(RAW)==pad(PARENT)
    pins=(RAW/'map-clock-review/ram-pins.txt').read_text().splitlines()
    assert sorted(pins)==sorted((PARENT/'map-clock-review/ram-pins.txt').read_text().splitlines())
    old,new=clocks(PARENT),clocks(RAW); common=old.keys()&new.keys()
    changed={n:[old[n],new[n]] for n in common if old[n]!=new[n]}
    assert not changed
    unresolved=[n for n,v in new.items() if not v]
    assert len(unresolved)==2 and all(n.endswith('gpll~PLL_RECONFIGFMAX_CAP_FF') for n in unresolved)
    ctext=(RAW/'map-audit/constraints.rpt').read_text()
    counts={x:sum(l.lstrip().startswith('; '+x+' ') for l in ctext.splitlines()) for x in ['set_false_path','set_max_delay','set_min_delay','set_multicycle_path','set_clock_groups']}
    assert counts=={'set_false_path':2,'set_max_delay':0,'set_min_delay':0,'set_multicycle_path':0,'set_clock_groups':0}
    cov=(RAW/'map-audit/coverage.rpt').read_text()
    coverage={n:int(re.search(r'; '+n+r'\s*;\s*(\d+)\s*;',cov)[1]) for n in ['no_clock','multiple_clock','generated_clock','loops','latches','pll_cross_check','uncertainty','no_input_delay','no_output_delay']}
    assert all(v==0 for n,v in coverage.items() if n not in ['no_input_delay','no_output_delay'])
    assert coverage['no_input_delay']==28 and coverage['no_output_delay']==214
    resources={k:resource(RAW,label) for k,label in [('registers','Total registers'),('RAMbits','Total block memory bits'),('DSPs','Total DSP Blocks'),('PLLs','Total PLLs')]}; resources['estimatedALMs']=alms(RAW)
    base={k:resource(PARENT,label) for k,label in [('registers','Total registers'),('RAMbits','Total block memory bits'),('DSPs','Total DSP Blocks'),('PLLs','Total PLLs')]}; base['estimatedALMs']=alms(PARENT)
    timing={}; regressions=[]
    dirs=['cpu-consumer-review','fdc-consumer-review']
    for d in dirs:
        timing[d]={}
        for c in CORNERS:
            timing[d][c]={}
            for p in sorted((RAW/d/c).glob('*-setup.rpt')):
                name=p.name
                q=PARENT/d/c/name
                a,b=exact_margin(q),exact_margin(p)
                delta=round(b-a,3)
                timing[d][c][name]={'jointR2Ns':a,'R4Ns':b,'deltaNs':delta}
                if delta < -0.8: regressions.append({'group':d,'corner':c,'path':name,'jointR2Ns':a,'R4Ns':b,'deltaNs':delta})
    focus={}
    for d,names in [('cpu-consumer-review',['f6-f0-setup.rpt','main_wz-setup.rpt','main_incdec-setup.rpt','main_regfile-setup.rpt']),('fdc-consumer-review',['count-state-setup.rpt','timeout-seek-setup.rpt','sector-state-setup.rpt'])]:
        focus[d]={}
        for c in ['slow-0C','slow-85C']:
            focus[d][c]={n:timing[d][c][n] for n in names}
    state='rejected-map-no-fit'
    result={
      'state':state,'fitEligible':False,'decision':'Do not start a fit: R4 fails the predeclared all-consumer map gate. Its target F6→F0 path regresses and becomes negative; register-file/WZ and FDC timeout→seek regressions exceed the 0.8 ns cap.',
      'inputCount':len(prep['sourceSHA256']),'evidenceCount':len(evidence),'evidenceArchiveSHA256':sha(ROOT/'build/native-joint-r4-bank-mux-evidence.tar.gz'),'sourceArchiveSHA256':prep['archiveSHA256'],'sourceManifestSHA256':prep['sourceManifestSHA256'],'firmwareSHA256':gates['firmwareSHA256'],'mappedROM':json.loads((RAW/'joint-ROM-review.json').read_text()),
      'mapElapsedSeconds':json.loads((RAW/'stage-map/status.json').read_text())['elapsedSeconds'],'auditCompletedAtUTC':json.loads((RAW/'map-audit-worker/status.json').read_text())['completedAtUTC'],
      'resourcesR4':resources,'resourcesJointR2':base,'resourceDelta':{k:resources[k]-base[k] for k in resources},
      'RAMGroups':len(ramrows(RAW)),'RAMPins':len(pins),'RAMPinsUnchanged':True,'PADParametersUnchanged':True,'commonRegisterClockOwnersUnchanged':len(common),'changedCommonClockOwners':changed,'unresolvedPLLInternalNodes':unresolved,
      'effectiveConstraintCounts':counts,'coverage':coverage,'consumerComparisons':timing,'slowCornerFocus':focus,'regressionsOver0p8Ns':regressions,
      'runtimeReference':launch['fullFitRuntimeReferenceToReportBeforeFutureFit'],'limits':'Unplaced map and consumer timing only. Not fitted timing closure or Pocket qualification. No fit, assembly, deployment, frozen source/SDC modification, or automatic job start.'
    }
    out=EV/'native-joint-r4-bank-mux-map-rejected-20261028.json'; out.write_text(json.dumps(result,indent=2)+'\n')
    (RAW/'map-review.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'state':state,'fitEligible':False,'resourceDelta':result['resourceDelta'],'focus':focus,'regressionCount':len(regressions),'firstRegressions':regressions[:12],'effectiveConstraintCounts':counts,'coverage':coverage},indent=2))
if __name__=='__main__': main()
