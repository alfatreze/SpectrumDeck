#!/usr/bin/env python3
"""Freeze the proven bank-reused ID16 read over immutable joint-r2."""
import hashlib,json,re,shutil,tempfile,tarfile
from pathlib import Path
from prepare_t80_bank_reused_read import cpu_transform,reg_transform,pack_transform
from test_t80_bank_reused_read_cpu import instrument_wz

ROOT=Path(__file__).resolve().parents[1]
EV=ROOT/'research/companion/diagnostic-target'
PROOF=ROOT/'build/t80-bank-reused-read-proof-results-r10/t80-bank-reused-read-proof-r10'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parent=json.loads((EV/'native-joint-r2-preparation.json').read_text())
    base=Path(parent['candidate']); old=parent['sourceSHA256']
    for name,digest in old.items(): assert sha(base/name)==digest,name
    proof=json.loads((PROOF/'proof-results.json').read_text())
    assert proof['state']=='passed-bank-reused-read-regressions'
    for name in ['tools/prepare_t80_bank_reused_read.py','tools/prepare_t80_register_writeback.py','tools/prepare_t80_control_cone.py','tools/prepare_t80_operand_routing.py','tools/prepare_t80_block_io.py','tools/test_t80_bank_reused_read_cpu.py','tools/run_t80_bank_reused_read_proof.py']:
        assert proof['inputSHA256'][name]==sha(ROOT/name),name
    assert proof['parentProofSHA256']==sha(EV/'t80-combined-read-write-results.json')
    assert proof['reuseSHA256']==sha(PROOF/'proof-reuse.json')
    assert proof['negative']['state']=='expected-wrong-read-bank-detected'
    assert set(proof['cases'])=={'block','extended','ports','instruction','interrupt'}
    assert proof['cases']['block']['generatedSHA256']['T80_Reg_WB.vhd']==proof['cases']['interrupt']['generatedSHA256']['T80_Reg_WB.vhd']
    transforms={'T80.vhd':cpu_transform,'T80_Reg.vhd':reg_transform,'T80_Pack.vhd':pack_transform}
    changes={'src/fpga/core/T80/'+n:fn((base/'src/fpga/core/T80'/n).read_text()) for n,fn in transforms.items()}
    for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']:
        assert proof['baselineSHA256'][n+'.vhd']==sha(base/'src/fpga/core/T80'/(n+'.vhd'))
    # Preserve all sequential CPU statements and priority, removing only the
    # old ID16-to-DI override now served by the selected register bank.
    before=(base/'src/fpga/core/T80/T80.vhd').read_text();after=changes['src/fpga/core/T80/T80.vhd']
    process_end='\tend process;'
    def seq_body(text):
        anchor=text.index('RegDIL <= WZ(7 downto 0);');start=text.rindex('\tprocess (',0,anchor);end=text.index(process_end,anchor)+len(process_end)
        return text[start:end]
    override=("\t\tif IncDec_16(2) = '1' and ((TState = 2 and MCycle /= \"001\") or (TState = 3 and MCycle = \"001\")) then\n"
              "\t\t\tRegDIH <= std_logic_vector(ID16(15 downto 8));\n"
              "\t\t\tRegDIL <= std_logic_vector(ID16(7 downto 0));\n\t\tend if;\n")
    oldseq=seq_body(before);newseq=seq_body(after)
    assert oldseq.count(override)==1 and override not in newseq and oldseq.replace(override,'')==newseq
    before_reg=(base/'src/fpga/core/T80/T80_Reg.vhd').read_text();after_reg=changes['src/fpga/core/T80/T80_Reg.vhd']
    assert before_reg[before_reg.index('\n\tDOAH <='):]==after_reg[after_reg.index('\n\tDOAH <='):]
    expected=instrument_wz(re.sub(r'\bT80\b','T80_block_io',changes['src/fpga/core/T80/T80.vhd'].replace('entity work.T80_Reg','entity work.T80_Reg_WB')),'candidate')
    regexpected=re.sub(r'\bT80_Reg\b','T80_Reg_WB',changes['src/fpga/core/T80/T80_Reg.vhd'])
    for profile in ['block','extended','instruction','ports','interrupt']:
        c=proof['cases'][profile]
        assert c['state']=='passed'
        if profile not in ['block','extended']:
            assert sha_bytes(expected)==c['generatedSHA256']['T80_block_io.vhd']
        assert sha_bytes(regexpected)==c['generatedSHA256']['T80_Reg_WB.vhd']
        for name in transforms:
            key='cpu-'+profile+'/real-binding/'+name
            assert proof['evidenceSHA256'][key]==sha_bytes(changes['src/fpga/core/T80/'+name])
    out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-cpu-bank-read-r6-',dir=ROOT/'build'))
    for n in old:
        q=out/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,q)
    for n,text in changes.items():(out/n).write_text(text)
    after_hash={n:sha(out/n) for n in old}
    assert {n for n in old if old[n]!=after_hash[n]}==set(changes)
    manifest=json.loads((base/'build/quartus-input-manifest.json').read_text())
    manifest['sourceSHA256']=after_hash
    manifest['candidateChanges'].append('Reuse selected register-bank increment/decrement words as the combinational ID16 result; retain existing writes/captures and control priorities; no added state or SDC.')
    (out/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    extras=['build/quartus-input-manifest.json']
    for n in ['audit_native_fullcore_map.tcl','audit_native_fullcore_clocks.tcl','audit_fdc_consumers.tcl','audit_cpu_consumers.tcl']:
        shutil.copy2(base/n,out/n);extras.append(n)
    shutil.copy2(ROOT/'tools/audit_native_fullcore_pad.tcl',out/'audit_native_fullcore_pad.tcl');extras.append('audit_native_fullcore_pad.tcl')
    archive=out.with_suffix('.tar.gz')
    with tarfile.open(archive,'w:gz') as t:
        for n in list(after_hash)+extras:t.add(out/n,arcname=n)
    fw=json.loads((EV/'native-fullcore-firmware-rebuild.json').read_text())
    assert fw['state']=='passed-byte-identical-frozen-ROM' and fw['romSHA256']==sha(out/'src/firmware/firmware.hex')
    result={'state':'prepared-cpu-bank-reused-read-r6-map-only','candidate':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'inputCount':len(after_hash),'sourceSHA256':after_hash,'sourceManifestSHA256':sha(out/'build/quartus-input-manifest.json'),'changedInputs':list(changes),'proofSHA256':sha(PROOF/'proof-results.json'),'proofArchiveSHA256':sha(ROOT/'build/t80-bank-reused-read-proof-results-r10.tar.gz'),'parentPreparationSHA256':sha(EV/'native-joint-r2-preparation.json'),'firmwareProofSHA256':sha(EV/'native-fullcore-firmware-rebuild.json'),'limits':'Map-only test candidate. No fit, assembly or deployment from this preparation.'}
    gates={'state':'source-FW-IP-constraints-reviewed-map-pending','inputCount':len(after_hash),'changedInputs':list(changes),'manifestSHA256':result['sourceManifestSHA256'],'firmwareProofSHA256':result['firmwareProofSHA256'],'constraints':'Strict unchanged two vendor exceptions; no new SDC or timing exceptions.','preselectedGates':'>=0.8ns overall main register-file gain at both slow corners vs archived r2; no other CPU/FDC regression >0.8ns; all focused holds >=0; no new combinational-boundary FFs; unchanged RAM/ROM/clocks/PAD; <=2000 extra ALUTs vs23528 parent; no ignored netlist-phase option.','runtimeReference':'Latest fit2h33m42; prior3h04m39; history1h27m35–4h41 plus audits and placement variability. Report before any fit launch.','limits':'Map only. Any gate failure means reject with no fit.'}
    (EV/'native-cpu-bank-read-r6-preparation.json').write_text(json.dumps(result,indent=2)+'\n')
    (EV/'native-cpu-bank-read-r6-source-gates.json').write_text(json.dumps(gates,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['candidate','archive','archiveSHA256','sourceManifestSHA256','proofSHA256']},indent=2))

def sha_bytes(data): return hashlib.sha256(data if isinstance(data,bytes) else data.encode()).hexdigest()

if __name__=='__main__': main()
