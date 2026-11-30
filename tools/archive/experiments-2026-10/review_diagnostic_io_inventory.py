#!/usr/bin/env python3
"""Classify every prior diagnostic delay gap; no delays/exceptions invented."""
import collections,hashlib,json,re
from pathlib import Path
from review_io_coverage import uncomment,coverage_ports
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 coverage=ROOT/'build/diagnostic-map-v6-retrieved/analysis/coverage.rpt'
 safe=ROOT/'src/fpga/diagnostic/companion_diagnostic_safe_pins.sv'
 wrapper=ROOT/'src/fpga/diagnostic/companion_diagnostic_apf_top.v'
 text=uncomment(safe.read_text());assignments={m[1]:(m[2].strip(),text.count('\n',0,m.start())+1,str(safe.relative_to(ROOT))) for m in re.finditer(r'assign\s+(\w+)\s*=([^;]+);',text)}
 text=uncomment(wrapper.read_text())
 for m in re.finditer(r"assign\s+(\w+)\s*=\s*(\d+'[bB][01zZ]+)\s*;",text):
  assignments[m[1]]=(m[2],text.count('\n',0,m.start())+1,str(wrapper.relative_to(ROOT)))
 rows=[]
 for direction,names in coverage_ports(coverage.read_text()).items():
  for name in names:
   base=re.sub(r'\[\d+\]$','',name)
   if base in assignments:
    expr,line,path=assignments[base]
    assert re.fullmatch(r"(?:\d*'[bBdDhH][0-9a-fA-FzZxX]+|[01]|\{\d+\{\d*'[bB][01zZ]+\}\})",expr),(name,expr)
    classification='static-source-constant-or-high-impedance'
    source={'path':path,'line':line,'expression':expr}
    treatment='Confirm fitted fan-in/output-enable and electrical safe level before exact static treatment'
   elif base.startswith('bridge_'):
    classification='active-APF-SPI-or-PAD';source={'path':'src/fpga/apf/apf_top.v'}
    treatment='Actual receive/transmit/PAD clocks, external setup/hold/turnaround; inherited nominal serial period is insufficient'
   elif base.startswith('video_') or (base.startswith('scal_') and not base.startswith('scal_aud')):
    classification='active-APF-video-DDIO';source={'path':'src/fpga/diagnostic/companion_diagnostic_core_body.svh'}
    treatment='Forwarded pixel/phase90 and DDIO data/control packing plus receiver timing'
   elif base.startswith(('audio_','scal_aud')):
    classification='active-APF-audio';source={'path':'src/fpga/diagnostic/companion_diagnostic_silence.sv'}
    treatment='Silent payload still has active MCLK/LRCK waveform and receiver clock requirements'
   else:raise ValueError('Unclassified delay-gap port '+name)
   rows.append({'port':name,'direction':direction,'classification':classification,'source':source,'requiredTreatment':treatment})
 assert len([r for r in rows if r['direction']=='input'])==4
 assert len([r for r in rows if r['direction']=='output'])==214
 record={'state':'all-prior-diagnostic-delay-gaps-source-classified','coverageSHA256':sha(coverage),'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [safe,wrapper,Path(__file__),ROOT/'tools/review_io_coverage.py']},
 'counts':dict(collections.Counter(r['classification'] for r in rows)),'ports':rows,
 'limits':'V6 unplaced delay-gap list, source constants only; no pin exclusions or I/O delays emitted. Reconcile V7/fitted fan-in/OE/DDIO and external receiver budgets. Counts are port entries, not independent paths.'}
 (ROOT/'research/companion/diagnostic-target/io-inventory-v6-results.json').write_text(json.dumps(record,indent=2)+'\n');print(record['counts'])
if __name__=='__main__':main()
