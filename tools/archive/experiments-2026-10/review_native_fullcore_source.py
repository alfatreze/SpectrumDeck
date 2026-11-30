#!/usr/bin/env python3
"""Source-level checks for the named full-core measurement export."""
import hashlib,json,re,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';prep=json.loads((ev/'native-fullcore-preparation.json').read_text());r=Path(prep['candidate'])
 inputs=prep['sourceSHA256'];assert len(inputs)==223 and all(sha(r/n)==h for n,h in inputs.items())
 oldroot=Path(json.loads((ROOT/'research/companion/wz-displacement/preparation.json').read_text())['candidate'])
 old=json.loads((oldroot/'build/quartus-input-manifest.json').read_text())['sourceSHA256'];assert all(sha(oldroot/n)==h for n,h in old.items())
 changed=[n for n,h in old.items() if inputs[n]!=h]
 expected=['src/firmware/firmware.hex','src/fpga/ap_core.qsf','src/fpga/core/core_constraints.sdc','src/fpga/core/core_top.sv',*[f'src/fpga/core/spectrumdeck_main_pll/spectrumdeck_main_pll.{ext}' for ext in ['v','qip','sopcinfo']]]
 assert set(changed)==set(expected),changed
 assert all(inputs[n]==h for n,h in old.items() if '/apf/' in n)
 def fsm(text):
  text=text.replace('always @(posedge ce_7mp or negedge pico_reset_n)','always @(posedge clk_pico or negedge pico_reset_n)')
  a=text.index('always @(posedge clk_pico or negedge pico_reset_n)',text.index('reg bridge_wstrb;'))
  b=text.index('ioctl_old_upload_req<=ioctl_upload_req;',a)+len('ioctl_old_upload_req<=ioctl_upload_req;')
  return text[a:b]
 core=(r/'src/fpga/core/core_top.sv').read_text();production=(ROOT/'src/fpga/core/core_top.sv').read_text()
 assert fsm(core)==fsm(production),'Tested native FSM differs'
 assert '.async_reset_n(guest_reset_n && !reset && integration_guest_reset_n)' in core
 assert '.reset_n(guest_reset_n)' in core and 'ioctl_guest_port guest_download_port(' in core
 assert all(core.count('.'+p+'(0)')==1 for p in ['COMPRESSED_ISA','ENABLE_IRQ','ENABLE_MUL','ENABLE_DIV'])
 assert '.aw(13)' not in core[core.index('// ROM - CPU code.'):core.index('// CPU-owned registered byte port')]
 assert '.host_finished(integration_host_finished)' in core and '.external_fault(integration_update_overflow)' in core
 sdc=(r/'src/fpga/core/core_constraints.sdc').read_text();assert not re.search(r'(?m)^\s*set_(false_path|max_delay|min_delay|multicycle_path|clock_groups)\b',sdc)
 apf=(r/'src/fpga/apf/apf_constraints.sdc').read_text();assert not re.search(r'(?m)^\s*set_(false_path|multicycle_path|clock_groups)\b',apf)
 q=(r/'src/fpga/ap_core.qsf').read_text();assert 'set_global_assignment -name VERILOG_FILE core/core_bridge_cmd.v' not in q
 assert 'set_global_assignment -name VERILOG_FILE core/companion_native_bridge_cmd.v' in q
 assert q.count('POWER_UP_LEVEL LOW')==4
 proof=json.loads((ev/'native-companion-island-results.json').read_text());build=Path(proof['build'])
 assert sha(r/'src/firmware/firmware.hex')==sha(build/'probe.hex')
 provenance=ROOT/('build/native-fullcore-firmware-provenance-'+prep.get('revision','initial')+'.tar.gz')
 assert not provenance.exists(),'Preserve provenance archive'
 with tarfile.open(provenance,'w:gz') as archive:
  for n,h in proof['sourceSHA256'].items():
   assert sha(ROOT/n)==h,n
   archive.add(ROOT/n,arcname='source/'+n)
  for n,h in proof['generatedSHA256'].items():
   assert sha(build/n)==h,n
   archive.add(build/n,arcname='linked-probe/'+n)
  archive.add(ev/'native-companion-island-results.json',arcname='native-companion-island-results.json')
 result={'state':'source-reviewed-for-map','candidate':str(r),'changedReferenceInputs':changed,'unchangedAPFInputs':sum('/apf/' in n for n in old),'inputCount':len(inputs),'nativeFSMMatchesActualTestedSourceExceptClockAlias':True,'effectiveSourceConstraintPolicy':'Clock definitions/uncertainty only, no broad exceptions; mapped effective report still required','firmwareProvenanceArchive':str(provenance),'firmwareProvenanceSHA256':sha(provenance),'sourceManifestSHA256':sha(r/'build/quartus-input-manifest.json'),'toolSHA256':sha(Path(__file__)),'limits':'Finite measurement exerciser with explicit diagnostic-only banks and no guest commit. Native metadata-read ABI not a drop-in replacement for product firmware. No renderer/product-native-boot/media/physical timing/device claim.'}
 (ev/'native-fullcore-source-review.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
