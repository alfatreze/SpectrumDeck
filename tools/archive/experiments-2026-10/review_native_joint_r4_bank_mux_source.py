#!/usr/bin/env python3
"""Verify the immutable R4 measurement candidate before a map decision."""
import hashlib,json,re
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
EV=ROOT/'research/companion/diagnostic-target'
sys.path.insert(0,str(ROOT/'tools'))
from prepare_t80_joint_r4_bank_mux import cpu_transform,pack_transform,reg_transform
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    r2=json.loads((EV/'native-joint-r2-preparation.json').read_text())
    prep=json.loads((EV/'native-joint-r4-bank-mux-preparation-20261028.json').read_text())
    cand=Path(prep['candidate']);parent=Path(r2['candidate'])
    assert sha(Path(prep['archive']))==prep['archiveSHA256']
    assert sha(Path(r2['archive']))==r2['archiveSHA256']
    assert len(prep['sourceSHA256'])==len(r2['sourceSHA256'])==224
    for n,h in r2['sourceSHA256'].items():assert sha(parent/n)==h,n
    for n,h in prep['sourceSHA256'].items():assert sha(cand/n)==h,n
    changed=sorted(n for n in prep['sourceSHA256'] if prep['sourceSHA256'][n]!=r2['sourceSHA256'][n])
    assert changed==['MEASUREMENT_ONLY.json','src/fpga/core/T80/T80.vhd','src/fpga/core/T80/T80_Pack.vhd','src/fpga/core/T80/T80_Reg.vhd']
    manifest=cand/'build/quartus-input-manifest.json'
    assert json.loads(manifest.read_text())['sourceSHA256']==prep['sourceSHA256']
    assert sha(manifest)==prep['sourceManifestSHA256']
    t80=parent/'src/fpga/core/T80'
    expected={
      'src/fpga/core/T80/T80_Pack.vhd':re.sub(r'\bT80_Reg\b','T80_Reg_WB',pack_transform((t80/'T80_Pack.vhd').read_text())),
      'src/fpga/core/T80/T80_Reg.vhd':reg_transform((t80/'T80_Reg.vhd').read_text()),
    }
    cpu=cpu_transform((t80/'T80.vhd').read_text()).replace('entity work.T80_Reg','entity work.T80_Reg_WB')
    expected['src/fpga/core/T80/T80.vhd']=re.sub(r'\bT80_Reg\b','T80_Reg_WB',cpu)
    for n,text in expected.items():assert (cand/n).read_text()==text,n
    regtext=(cand/'src/fpga/core/T80/T80_Reg.vhd').read_text()
    assert 'IDReadSelect' not in regtext and 'ID16ReadAddr <= "000" when AddrA="111" else AddrA;' in regtext
    assert regtext.count('bank_inc(to_integer(unsigned(ID16ReadAddr)))')==1
    assert regtext.count('bank_dec(to_integer(unsigned(ID16ReadAddr)))')==1
    assert 'ID16ReadAddr' not in cpu and 'IDReadSelect =>' not in cpu
    for n in ['src/fpga/ap_core.qsf','src/fpga/core/core_constraints.sdc','src/fpga/apf/apf_constraints.sdc','src/fpga/core/core_top.sv','src/fpga/core/PLL.v','src/firmware/firmware.hex','src/fpga/core/gs105b.mif','build/firmware/build-manifest.json']:
        assert (cand/n).read_bytes()==(parent/n).read_bytes(),n
    fw=json.loads((EV/'native-fullcore-firmware-rebuild.json').read_text())
    assert fw['state']=='passed-byte-identical-frozen-ROM'
    words=(cand/'src/firmware/firmware.hex').read_text().split()
    assert len(words)==4096 and all(len(x)==8 for x in words)
    assert sha(cand/'src/firmware/firmware.hex')==fw['romSHA256']
    top=(cand/'src/fpga/core/core_top.sv').read_text();assert '.MEM_INIT_FILE("../../firmware/firmware.hex")' in top
    proof=json.loads((EV/'native-joint-r4-bank-mux-selector-proof-20261028.json').read_text())
    assert proof['state']=='passed-selector-equivalence-and-four-paired-cpu-profiles'
    assert len(proof['pairedProfiles'])==4
    assert sha(EV/'native-joint-r4-bank-mux-selector-proof-20261028.json')==prep['proofSHA256']
    assert sha(ROOT/'build/native-joint-r4-bank-mux-proof-retrieved/../native-joint-r4-bank-mux-proof-results.tar.gz')==proof['resultsArchiveSHA256']
    inherited={
      'native-joint-r2-source-gates.json':'source-firmware-IP-constraint-identity-reviewed-pending-map',
      'native-joint-r2-map-review.json':'reviewed-for-measurement-fit-not-timing-acceptance'}
    for n,s in inherited.items():assert json.loads((EV/n).read_text())['state']==s,n
    physical=json.loads((EV/'native-joint-r2-physical-triage.json').read_text())
    assert physical['state']=='physical-timing-not-closed-initial-triage-complete' and physical['verifiedFrozenInputs']==224
    result={'state':'passed-source-firmware-project-constraint-and-cpu-proof-identity-review-pending-map',
      'candidateArchiveSHA256':prep['archiveSHA256'],'sourceManifestSHA256':prep['sourceManifestSHA256'],'inputCount':224,'changedInputs':changed,
      'identityFilesByteIdenticalToR2':['src/fpga/ap_core.qsf','src/fpga/core/core_constraints.sdc','src/fpga/apf/apf_constraints.sdc','src/fpga/core/core_top.sv','src/fpga/core/PLL.v','src/firmware/firmware.hex','src/fpga/core/gs105b.mif','build/firmware/build-manifest.json'],
      'firmwareSHA256':sha(cand/'src/firmware/firmware.hex'),'firmwareWords':len(words),'coreTopUsesFirmwareHex':True,
      'cpuProofSHA256':sha(EV/'native-joint-r4-bank-mux-selector-proof-20261028.json'),'cpuProfiles':{k:v['state'] for k,v in proof['pairedProfiles'].items()},
      'resultsArchiveSHA256':proof['resultsArchiveSHA256'],'inheritedR2Reviews':inherited,'inheritedPhysicalState':physical['state'],
      'constraints':'R2 QSF/SDCs inherited byte-identically; no new exception or clock constraint. Existing unresolved R2 physical/CDC/I/O gates remain.',
      'limits':'Source and finite CPU proof gates pass. No R4 map, fit, timing closure, physical/device qualification or deployment.'}
    out=EV/'native-joint-r4-bank-mux-source-gates-20261028.json';out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
