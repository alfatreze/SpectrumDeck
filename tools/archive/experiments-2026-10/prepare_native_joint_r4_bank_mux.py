#!/usr/bin/env python3
"""Freeze an isolated R4 candidate from the measured joint-r2 snapshot."""
import hashlib, json, shutil, tarfile, tempfile
from pathlib import Path
from prepare_t80_joint_r4_bank_mux import cpu_transform, pack_transform, reg_transform

ROOT=Path(__file__).resolve().parents[1]
EV=ROOT/'research/companion/diagnostic-target'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parent_record=json.loads((EV/'native-joint-r2-preparation.json').read_text())
    parent=Path(parent_record['candidate'])
    assert sha(Path(parent_record['archive']))==parent_record['archiveSHA256']
    assert len(parent_record['sourceSHA256'])==224
    for n,h in parent_record['sourceSHA256'].items(): assert sha(parent/n)==h,n
    proof=json.loads((EV/'native-joint-r4-bank-mux-selector-proof-20261028.json').read_text())
    assert proof['state']=='passed-exhaustive-selector-equivalence'

    out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-joint-r4-bank-mux-',dir=ROOT/'build'))
    shutil.copytree(parent,out,dirs_exist_ok=True)
    t80=out/'src/fpga/core/T80'
    (t80/'T80_Pack.vhd').write_text(pack_transform((t80/'T80_Pack.vhd').read_text()))
    (t80/'T80_Reg.vhd').write_text(reg_transform((t80/'T80_Reg.vhd').read_text()))
    cpu=cpu_transform((t80/'T80.vhd').read_text())
    cpu=cpu.replace('entity work.T80_Reg','entity work.T80_Reg_WB')
    import re
    cpu=re.sub(r'\bT80_Reg\b','T80_Reg_WB',cpu)
    (t80/'T80.vhd').write_text(cpu)

    meta=out/'MEASUREMENT_ONLY.json'; data=json.loads(meta.read_text())
    data['cpuExperiment']={
        'change':'R2 per-bank ID16 values selected by binary AddrA, with AddrA=7 normalized to bank0 to preserve the proven R2 one-hot decode semantics',
        'proof':'native-joint-r4-bank-mux-selector-proof-20261028.json',
        'noPipelineOrClockChange':True,'notForDeployment':True}
    meta.write_text(json.dumps(data,indent=2)+'\n')

    current=dict(parent_record['sourceSHA256'])
    changed=['MEASUREMENT_ONLY.json','src/fpga/core/T80/T80_Pack.vhd','src/fpga/core/T80/T80_Reg.vhd','src/fpga/core/T80/T80.vhd']
    for n in changed: current[n]=sha(out/n)
    mp=out/'build/quartus-input-manifest.json';manifest=json.loads(mp.read_text());manifest['sourceSHA256']=current
    mp.write_text(json.dumps(manifest,indent=2)+'\n')
    assert len(current)==224 and all(sha(out/n)==h for n,h in current.items())
    archive=ROOT/'build/native-joint-r4-bank-mux-inputs-20261028.tar.gz'
    assert not archive.exists(),'Preserve all previous candidate archives'
    with tarfile.open(archive,'w:gz') as tar:
        for p in sorted(out.rglob('*')):
            if p.is_file(): tar.add(p,arcname=str(p.relative_to(out)))
    rec={'state':'prepared-isolated-candidate-needs-paired-proof-and-map-gates',
      'candidate':str(out),'archive':str(archive),'archiveSHA256':sha(archive),
      'parentPreparation':'research/companion/diagnostic-target/native-joint-r2-preparation.json',
      'parentArchiveSHA256':parent_record['archiveSHA256'],'inputCount':len(current),'sourceSHA256':current,
      'sourceManifestSHA256':sha(mp),'changedInputs':[n for n in current if current[n]!=parent_record['sourceSHA256'][n]],
      'proof':'research/companion/diagnostic-target/native-joint-r4-bank-mux-selector-proof-20261028.json',
      'proofSHA256':sha(EV/'native-joint-r4-bank-mux-selector-proof-20261028.json'),
      'preparationToolSHA256':sha(Path(__file__)),'transformToolSHA256':sha(ROOT/'tools/prepare_t80_joint_r4_bank_mux.py'),
      'limits':'Frozen isolated measurement package only. No full-core paired VHDL proof or Quartus map is implied by preparation.'}
    (EV/'native-joint-r4-bank-mux-preparation-20261028.json').write_text(json.dumps(rec,indent=2)+'\n')
    print(json.dumps({k:rec[k] for k in ['state','candidate','archive','archiveSHA256','inputCount','changedInputs']},indent=2))

if __name__=='__main__': main()
