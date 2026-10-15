#!/usr/bin/env python3
"""Freeze V12: generated14MHz PLL plus measured incremental diagnostic firmware."""
import hashlib,json,re,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target';parent=evidence/'project-export-v11-results.json';prior=json.loads(parent.read_text());base=ROOT/'build/diagnostic-export-v11'
 for n,h in prior['exportSHA256'].items():assert sha(base/n)==h,n
 generation=ROOT/'build/diagnostic-14mhz-pll';worker=json.loads((generation/'worker.json').read_text());assert worker['state']=='complete' and worker['returnCode']==0
 assert worker['availableMemoryBytesBefore']>1024**3 and worker['freeBytesBefore']>1024**3
 for n,h in worker['outputSHA256'].items():assert sha(generation/n)==h,n
 name='spectrumdeck_main_pll';rtl=(generation/'generated'/f'{name}.v').read_text()
 fields={k:re.search(r'\.'+k+r'\(([^\n]+)\)',rtl)[1] for k in ['reference_clock_frequency','number_of_clocks','output_clock_frequency0','output_clock_frequency1','output_clock_frequency2','phase_shift2','duty_cycle2']}
 assert fields=={'reference_clock_frequency':'"74.25 MHz"','number_of_clocks':'3','output_clock_frequency0':'"112.000000 MHz"','output_clock_frequency1':'"56.000000 MHz"','output_clock_frequency2':'"14.000000 MHz"','phase_shift2':'"0 ps"','duty_cycle2':'50'},fields
 ep=evidence/'diagnostic-firmware-14mhz-build-results.json';fwrecord=json.loads(ep.read_text());fw=ROOT/'build/diagnostic-firmware-14mhz'
 for n,h in fwrecord['sourceSHA256'].items():assert sha(ROOT/n)==h,n
 for n,h in fwrecord['generatedSHA256'].items():assert sha(fw/n)==h,n
 native=json.loads((evidence/'diagnostic-14mhz-entrypoint-results.json').read_text());assert native['state']=='passed-14MHz-marker-free-entrypoint' and native['firmwareBuildEvidenceSHA256']==sha(ep)
 assert fwrecord['configuration']['clock_hz']==14000000
 out=ROOT/'build/diagnostic-export-v12';assert not out.exists();shutil.copytree(base,out)
 shutil.copyfile(fw/'firmware.hex',out/'project/diagnostic/firmware.hex')
 assert (fw/'font.hex').read_bytes()==(base/'project/diagnostic/font.hex').read_bytes()
 assert (fw/'configured_top.v').read_bytes()==(base/'project/diagnostic/configured_top.v').read_bytes()
 body=out/'project/diagnostic/companion_diagnostic_core_body.svh';text=body.read_text();assert text.count('.CLOCK_HZ(7000000)')==1;body.write_text(text.replace('.CLOCK_HZ(7000000)','.CLOCK_HZ(14000000)'))
 assert body.read_bytes()==(ROOT/'build/diagnostic-14mhz-entrypoint/companion_diagnostic_core_body.svh').read_bytes()
 for f in (generation/'generated').iterdir():
  assert f.suffix in ['.v','.qip','.cmp','.sopcinfo'],f
  dest=out/'project/diagnostic/ip/supervisor_pll'/f.name;shutil.copyfile(f,dest)
  if f.suffix=='.qip':
   q=dest.read_text();anchor=f'set_global_assignment -library "{name}" -name QIP_FILE [file join $::quartus(qip_path) "{name}.qip"]\n';assert q.count(anchor)==1;dest.write_text(q.replace(anchor,''))
 shutil.copyfile(ROOT/'configs/diagnostic-target-14mhz.json',out/'configuration.json')
 hashes={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()};changed={n for n,h in hashes.items() if prior['exportSHA256'].get(n)!=h}
 expected={'configuration.json','project/diagnostic/firmware.hex','project/diagnostic/companion_diagnostic_core_body.svh',*[f'project/diagnostic/ip/supervisor_pll/{name}.{ext}' for ext in ['v','qip','sopcinfo']]};assert changed==expected,changed
 for n,h in prior['exportSHA256'].items():assert sha(base/n)==h,n
 record={'state':'V12-14MHz-generated-PLL-and-incremental-firmware-not-mapped','exportSHA256':hashes,'changedFiles':sorted(changed),'parentEvidenceSHA256':sha(parent),'generationWorkerSHA256':sha(generation/'worker.json'),'requestedPLLFields':fields,'configuration':fwrecord['configuration'],'firmwareBuildEvidenceSHA256':sha(ep),'nativeEvidenceSHA256':sha(evidence/'diagnostic-14mhz-entrypoint-results.json'),'toolSHA256':sha(Path(__file__)),'qipCorrection':'Removed exactly one vendor-generated self-QIP assignment; vendor RTL untouched.','limits':'Strict inherited SDC unchanged. No timing exception adoption, fit, physical frequency/phase/CDC/IO/packing or Pocket qualification. Frozen V11/reference inputs unchanged.'}
 (evidence/'project-export-v12-results.json').write_text(json.dumps(record,indent=2)+'\n');print('V12 frozen, changed:',sorted(changed))
if __name__=='__main__':main()
