#!/usr/bin/env python3
"""Version the subsystem manifest with prepared clock/lifecycle dependencies."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 base=ROOT/'research/companion/diagnostic-target/supervisor-source-manifest.json';old=json.loads(base.read_text())
 groups={g:{n:sha(ROOT/n) for n in paths} for g,paths in old['groups'].items()}
 extra=['src/fpga/core/companion_diagnostic_lifecycle.sv','src/fpga/diagnostic/companion_diagnostic_clocks.sv','src/fpga/diagnostic/companion_diagnostic_silence.sv']+[str(p.relative_to(ROOT)) for p in (ROOT/'src/fpga/diagnostic/ip').rglob('*') if p.is_file()]
 groups['diagnostic-clock-and-lifecycle-preparation']={n:sha(ROOT/n) for n in extra}
 record={**old,'state':'clock-and-managed-lifecycle-subsystem-verified-physical-top-incomplete','baseManifestSHA256':sha(base),'groups':groups,'pixelPllReviewSHA256':sha(ROOT/'research/companion/diagnostic-target/pixel-pll-generation-review.json'),
  'toolSHA256':sha(Path(__file__)),'qualification':'V2 source hashes explicitly supersede subsystem revision; previous manifest/source/runner snapshots and Git commit75b1ba6 retain historical proof. Physical top and all clock/resource/constraint/physical gates remain. No QSF/SDC/map/fit/assembly emitted.'}
 record['clocks'][2]['gate']='Generated12.288MHz0/20345ps IP reviewed; actual hierarchy/global routing/effective clock/DDIO/half-cycle/all-corner qualification pending.'
 record['physicalTargetGates'][4]='Bind reviewed7MHz/12.288MHz+90 IP to actual fulltop consumers/global routes, joint drained transport lifetime/local reset release, lock-loss/occupied-reset recovery'
 dest=ROOT/'research/companion/diagnostic-target/supervisor-source-manifest-v2.json'
 if dest.exists():raise ValueError('Preserve existing versioned manifest')
 dest.write_text(json.dumps(record,indent=2)+'\n');print('Verified',sum(map(len,groups.values())),'clock/lifecycle/subsystem sources; full physical top incomplete')
if __name__=='__main__':main()
