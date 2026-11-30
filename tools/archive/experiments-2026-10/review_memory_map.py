#!/usr/bin/env python3
"""Review retrieved, hash-verified supervisor resource and timing evidence."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    evidence=ROOT/'research/companion/memory32k';out=evidence/'completed-map'
    verification=json.loads((out/'build/memory-review-verification.json').read_text())
    for name,digest in verification['reportSHA256'].items():
        if hashlib.sha256((out/name).read_bytes()).hexdigest()!=digest:raise RuntimeError('Report changed: '+name)
    candidate=Path(json.loads((evidence/'preparation.json').read_text())['candidate'])
    old=(candidate/'src/fpga/ap_core.qsf').read_text().splitlines()
    new=(out/'src/fpga/ap_core.qsf').read_text().splitlines()
    # Ignore newline encoding only; permit one explicit version metadata update.
    differences=[(a,b) for a,b in zip(old,new) if a!=b]
    if len(old)!=len(new) or len(differences)!=1 or not all('LAST_QUARTUS_VERSION' in x for x in differences[0]):raise RuntimeError('Unreviewed QSF mutation')
    summary=(out/'src/fpga/output_files/ap_core.map.summary').read_text()
    resources={}
    for label in ['Total registers','Total block memory bits','Total DSP Blocks','Total PLLs']:
        resources[label]=int(re.search(re.escape(label)+r'\s*:\s*([\d,]+)',summary)[1].replace(',',''))
    report=(out/'src/fpga/output_files/ap_core.map.rpt').read_text();ram=[]
    for line in report.splitlines():
        f=[x.strip() for x in line.split(';')[1:-1]]
        if len(f)==9 and ('|sprom:pico_rom|' in f[0] or re.search(r'\|spram:picoram\[[0-3]\].pico_ram\|',f[0])) and f[2] in ('ROM','Simple Dual Port'):
            ram.append(dict(zip(['name','type','mode','depthA','widthA','depthB','widthB','bits','initializer'],f)))
    if len(ram)!=5:raise RuntimeError('Unexpected supervisor RAM Summary rows')
    for r in ram:
        rom='|sprom:pico_rom|' in r['name']
        if (r['depthA'],r['widthA'],r['bits'])!=('8192','32' if rom else '8','262144' if rom else '65536'):raise RuntimeError('Wrong memory shape')
        if rom and (r['type']!='M10K block' or r['initializer']=='None'):raise RuntimeError('Missing initialized M10K ROM')
        if not rom and (r['depthB'],r['widthB'])!=('8192','8'):raise RuntimeError('Wrong RAM read port')
    timing={}
    for p in (out/'build/timing-audit-post-map').glob('*.rpt'):
        match=re.search(r'Worst case slack is ([+-]?\d+\.\d+)',p.read_text())
        if match:timing[p.stem]=float(match[1])
    coverage={}
    for line in (out/'build/timing-audit-post-map/coverage.rpt').read_text().splitlines():
        f=[x.strip() for x in line.split(';')[1:-1]]
        if len(f)==2 and f[1].isdigit():coverage[f[0]]=int(f[1])
    for name in ('no_clock','multiple_clock','generated_clock'):
        if coverage.get(name)!=0:raise RuntimeError('Clock coverage failed: '+name)
    clocks=(out/'build/timing-audit-post-map/clocks.rpt').read_text()
    sdram=next(line for line in clocks.splitlines() if line.startswith(';') and line.split(';')[1].strip()=='spectrumdeck_sdram')
    fields=[x.strip() for x in sdram.split(';')[1:-1]]
    for index,expected in ((2,1000/112),(4,1000/224),(5,1000/112)):
        if abs(float(fields[index])-expected)>.02:raise RuntimeError('Forwarded SDRAM waveform changed')
    status=json.loads((out/'build/quartus/candidate-flow-status.json').read_text())
    result={'candidateRoot':verification['root'],'flow':status,'resources':resources,'predecessor':{'registers':14992,'blockMemoryBits':1312864,'DSP':14,'PLL':2},
            'deltaRegisters':resources['Total registers']-14992,'deltaBlockMemoryBits':resources['Total block memory bits']-1312864,
            'supervisorMemoryRows':ram,'coverage':coverage,'postMapWorstSlackNs':timing,'forwardedSDRAMClock':sdram,
            'inputCount':len(verification['inputSHA256']),'inputSHA256':verification['inputSHA256'],'reportSHA256':verification['reportSHA256'],
            'qsfChange':differences,'qualification':'Shape/inference and default-corner unplaced estimates only. RAM AUTO allocation and physical block counts remain fitted gates; no resource adoption, timing closure, APF or Pocket qualification.',
            'limits':['ROM is explicitly M10K; four byte RAM banks are AUTO, not a measured M10K block count','Map includes different firmware/startup and illustrative state; register delta is not isolated depth-only cost','Existing I/O coverage gaps and retained legacy exceptions remain','Full four-corner baseline/strict fit and stack/call-path/device gates remain open']}
    (evidence/'map-review.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['resources','deltaRegisters','deltaBlockMemoryBits','coverage']},indent=2))
if __name__=='__main__':main()
