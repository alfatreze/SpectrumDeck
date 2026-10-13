#!/usr/bin/env python3
"""Verify generated vendor pixel PLL and export a nonrecursive isolated QIP."""
import argparse,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--generation',required=True,type=Path);args=parser.parse_args()
 src=args.generation.resolve();worker=json.loads((src/'worker.json').read_text())
 if worker['state']!='complete' or worker['returnCode']!=0:raise ValueError('PLL generation did not succeed')
 if worker['freeBytesBefore']<1024**3:raise ValueError('Capacity guard failed')
 for name,digest in worker['outputSHA256'].items():
  if sha(src/name)!=digest:raise ValueError('Generated file drift: '+name)
 name='spectrumdeck_diagnostic_pixel_pll';rtl=(src/'generated'/f'{name}.v').read_text();qip=(src/'generated'/f'{name}.qip').read_text()
 fields={k:re.search(r'\.'+k+r'\(([^\n]+)\)',rtl).group(1) for k in ['reference_clock_frequency','number_of_clocks','output_clock_frequency0','output_clock_frequency1','phase_shift0','phase_shift1','duty_cycle0','duty_cycle1']}
 expected={'reference_clock_frequency':'"74.25 MHz"','number_of_clocks':'2','output_clock_frequency0':'"12.288000 MHz"','output_clock_frequency1':'"12.288000 MHz"','phase_shift0':'"0 ps"','phase_shift1':'"20345 ps"','duty_cycle0':'50','duty_cycle1':'50'}
 if fields!=expected:raise ValueError('Unexpected generated frequency/phase contract: '+str(fields))
 if worker['requestedParameters']['gui_phase_shift_deg1']!='90' or worker['requestedParameters']['gui_ps_units1']!='degrees':raise ValueError('Phase request units drift')
 anchor=f'set_global_assignment -library "{name}" -name QIP_FILE [file join $::quartus(qip_path) "{name}.qip"]\n'
 if qip.count(anchor)!=1:raise ValueError('Vendor recursive QIP anchor drift')
 repaired=qip.replace(anchor,'')
 out=ROOT/'src/fpga/diagnostic/ip/pixel_pll'
 if out.exists():raise ValueError('Preserve existing IP export')
 out.mkdir(parents=True);(out/f'{name}.v').write_bytes((src/'generated'/f'{name}.v').read_bytes());(out/f'{name}.qip').write_text(repaired)
 initial=ROOT/'build/diagnostic-pixel-pll/initial-generation';failed=json.loads((initial/'worker.json').read_text())
 for n,digest in failed['outputSHA256'].items():
  if sha(initial/n)!=digest:raise ValueError('Preserved failed generation drift: '+n)
 record={'state':'generated-reviewed-not-mapped','worker':worker,'workerSHA256':sha(src/'worker.json'),'fields':fields,
  'encodedPhaseDegrees':20345*1e-12*12288000*360,'requestedPhaseDegrees':90,
  'originalQipSHA256':sha(src/'generated'/f'{name}.qip'),'qipCorrection':'Removed exactly one generated self-QIP assignment; vendor RTL unchanged.',
  'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in out.iterdir()},'toolSHA256':sha(Path(__file__)),
  'preservedFailure':{'workerSHA256':sha(initial/'worker.json'),'state':failed['state'],'returnCode':failed['returnCode'],'outputSHA256':failed['outputSHA256'],'reason':'Bundled Java JIT SIGSEGV in NamespaceCmd.findNamespaceVar; identical PLL request recovered with JAVA_TOOL_OPTIONS=-Xint'},
  'limits':['Generator legal-settings report and wrapper parameters are not routed frequency/phase/timing evidence.','Vendor SOPCinfo gui_actual frequency/phase fields remain0; they are not an observed output clock.','QIP repair requires Quartus hierarchy/map closure, actual clocks, all corners, DDIO/half-cycle/I/O qualification.','Vendor IP retains applicable Altera terms; no production/frozen IP modified; no map/fit/assembly/device deployment.']}
 dest=ROOT/'research/companion/diagnostic-target/pixel-pll-generation-review.json'
 if dest.exists():raise ValueError('Preserve existing review')
 dest.write_text(json.dumps(record,indent=2)+'\n');print('Reviewed12.288MHz0/20345ps vendor PLL; nonrecursive QIP exported, no map/fit')
if __name__=='__main__':main()
